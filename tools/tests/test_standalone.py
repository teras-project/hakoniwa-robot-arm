"""The offline suite must not rely on a Foundation or on sibling checkouts."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import standalone as cli


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "arm checkout"
    root.mkdir()
    monkeypatch.setattr(cli, "ROOT", root)
    for name in (
        "HAKONIWA_COMPOSER",
        "HAKONIWA_BUSINESS_PACK_ROOT",
        "HAKONIWA_ROBOT_RUNTIME_ROOT",
        "HAKONIWA_MUJOCO_ROBOTS_ROOT",
        "HAKONIWA_MBODY_REGISTRY_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HAKONIWA_WORK_DIR", str(tmp_path / "custom work"))
    monkeypatch.chdir(tmp_path)
    return root


def test_rpc_service_selection(tmp_path):
    config = tmp_path / "service.json"
    config.write_text("{}")
    install = ["install", "--robot", "so101", "--rpc-service-config", str(config)]
    with pytest.raises(SystemExit):
        cli.arguments(install)
    for extra in (["--gamepad"], ["--ros2", "jazzy"], ["--shared-root", str(tmp_path)]):
        with pytest.raises(SystemExit):
            cli.arguments([*install, "--rpc-manifest", "providers.json", *extra])
    from install_state import files

    report = {"robot": "so101", "rpc_service_config": str(config), "rpc_digest": files(config)}
    args = ["run", "--robot", "so101"]
    with pytest.raises(RuntimeError, match="rpc-service-config"):
        cli.Installer(cli.arguments([*args, "start"])).check_identity(report)
    runner = cli.Installer(cli.arguments([*args, "--rpc-service-config", str(config), "start"]))
    runner.check_identity(report)
    config.write_text("[]")
    with pytest.raises(RuntimeError, match="definition changed"):
        runner.check_identity(report)
    cli.Installer(cli.arguments([*args, "stop"])).check_identity(report)


@pytest.mark.parametrize("robot", cli.ROBOTS)
def test_robot_inputs(robot):
    args = cli.arguments(["install", "--robot", robot])
    installer = cli.Installer(args)
    for path in (installer.cli, installer.runtime, installer.forge):
        assert path.is_file() and robot in path.name
    directory = installer.runtime.parent
    manifest = json.loads((directory / "asset-manifest.json").read_text())
    assert (
        manifest["model"]
        == {
            "nova5": "nova5.contact.xml",
            "fr5": "FR5WM.contact.xml",
            "so101": "so101.xml",
        }[robot]
    )
    state = next(c for c in manifest["components"] if c["type"] == "joint_state")
    joints = json.loads((directory / state["config"]).read_text())["spec"]["joints"]
    demo = json.loads((directory / "demo-trajectory.json").read_text())
    assert [j["name"] for j in joints] == demo["joint_names"]
    assert all(len(p["positions"]) == len(joints) for p in demo["points"])


@pytest.mark.parametrize("robot", (*cli.ROBOTS, "iiwa14"))
def test_recipes_cover_the_standalone_pins(robot):
    installer = cli.Installer(cli.arguments(["install", "--robot", robot]))
    pins = json.loads((cli.ROOT / "versions/standalone.json").read_text())
    runtime = yaml.safe_load(installer.runtime.read_text())
    forge = yaml.safe_load(installer.forge.read_text())
    requirements = runtime["recipe_local_requirements"] | forge["recipe_local_requirements"]
    assert {
        name: spec["source"]["revision"]
        for name, spec in runtime["foundation_requirements"].items()
    } == pins["foundation"]
    assert requirements[cli.RUNTIME]["source"]["url"] == pins["runtime"]["url"]
    assert requirements[cli.RUNTIME]["source"]["revision"] == "main"
    assert set(requirements) == {cli.COMPOSER, cli.RUNTIME, *pins["recipe"]}
    model = yaml.safe_load((cli.ROOT / "sources/models" / robot / "source.yaml").read_text())
    for name, pin in {
        cli.COMPOSER: pins[cli.COMPOSER],
        **pins["foundation"],
        **pins["recipe"],
        cli.RUNTIME: pins["runtime"]["revision"],
        "model": model["revision"],
    }.items():
        installer.validate_pin(name, pin)


def test_checks_are_offline_and_invalid_id_is_rejected(workspace, monkeypatch):
    monkeypatch.setattr(cli, "check_host", lambda: None)
    assert cli.main(["install", "--check"]) == 0
    with pytest.raises(SystemExit):
        cli.main(["install", "--robot", "../other"])
    assert list(workspace.parent.iterdir()) == [workspace]


def test_missing_prerequisite_is_actionable(workspace, monkeypatch, capsys):
    monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)
    assert cli.main(["install", "--check"]) == 1
    error = capsys.readouterr().err
    assert "apt install" in error and "ruby" in error
    assert not (workspace.parent / "hakoniwa-business-pack").exists()


def stub_executable(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\n" + body + "\n")
    path.chmod(0o755)


@pytest.mark.parametrize("action", ["install", "test"])
def test_macos_bootstrap_uses_homebrew_prefix(tmp_path, monkeypatch, action):
    prefix = tmp_path / "custom brew"
    tools = prefix / "bin"
    python = prefix / "opt/python@3.13/bin/python3.13"
    ruby = prefix / "opt/ruby/bin/ruby"
    stub_executable(tools / "uname", "echo Darwin")
    stub_executable(tools / "brew", '[[ "$*" == --prefix ]] && echo "$PREFIX"')
    monkeypatch.setenv("PREFIX", str(prefix))
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    monkeypatch.setenv("CMAKE_PREFIX_PATH", "/existing")
    script = TOOLS.parent / f"{action}.sh"
    stub_executable(tools / "xcode-select", "exit 1")
    out = subprocess.run([script], capture_output=True, text=True)
    assert out.returncode and "xcode-select --install" in out.stderr
    stub_executable(tools / "xcode-select", "exit 0")
    out = subprocess.run([script], capture_output=True, text=True)
    assert out.returncode and "brew install ruby" in out.stderr
    stub_executable(ruby, "exit 0")
    stub_executable(python, 'echo "$4"; command -v ruby; echo "$CMAKE_PREFIX_PATH"')
    output = subprocess.check_output([script], text=True)
    assert output.splitlines() == [
        action,
        str(ruby),
        f"{prefix}/opt/boost:{prefix}/opt/glfw:/existing",
    ]


def test_linux_bootstrap_can_use_side_by_side_python(tmp_path, monkeypatch):
    stub_executable(tmp_path / "uname", "echo Linux")
    stub_executable(tmp_path / "python3", "exit 1")
    stub_executable(tmp_path / "python3.13", '[[ "$3" == -c ]] || printf "%s\\n" "$4"')
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    output = subprocess.check_output([TOOLS.parent / "install.sh"], text=True)
    assert output.strip() == "install"


@pytest.mark.parametrize(
    ("action", "complete_candidate", "selected"),
    [("install", True, "complete"), ("install", False, "incomplete"), ("test", True, "incomplete")],
)
def test_linux_bootstrap_prefers_build_ready_python_only_for_install(
    tmp_path, monkeypatch, action, complete_candidate, selected
):
    stub_executable(tmp_path / "uname", "echo Linux")
    for command in ("bash", "dirname"):
        (tmp_path / command).symlink_to(Path(subprocess.check_output(
            ["/bin/bash", "-c", f"command -v {command}"], text=True
        ).strip()))
    stub_executable(
        tmp_path / "python3",
        'if [[ "$3" == -c ]]; then\n'
        '    [[ "$6" != install ]] || exit 2\n'
        'else\n'
        '    echo incomplete\n'
        'fi',
    )
    if complete_candidate:
        stub_executable(tmp_path / "python3.12", '[[ "$3" == -c ]] || echo complete')
    monkeypatch.setenv("PATH", str(tmp_path))
    assert subprocess.check_output([TOOLS.parent / f"{action}.sh"], text=True).strip() == selected


def test_macos_prerequisites(workspace, monkeypatch, capsys):
    monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(cli.platform, "machine", lambda: "x86_64")
    assert cli.main(["install", "--check"]) == 1
    assert "arm64" in capsys.readouterr().err
    monkeypatch.setattr(cli.platform, "machine", lambda: "arm64")
    assert cli.main(["install", "--check", "--ros2", "jazzy"]) == 1
    assert "Ubuntu 24.04" in capsys.readouterr().err
    monkeypatch.setattr(cli.shutil, "which", lambda name: name if name != "readelf" else None)
    monkeypatch.setattr(cli.subprocess, "check_output", lambda *a, **kw: "cmake version 3.30")
    headers = []

    def probe(cmd, *, input, **kwargs):
        headers.append(input.strip())
        return subprocess.CompletedProcess(cmd, int("GLFW" in input))

    monkeypatch.setattr(cli.subprocess, "run", probe)
    assert cli.main(["install", "--check"]) == 1
    assert "#include <OpenGL/gl.h>" in headers
    assert "brew install glfw" in capsys.readouterr().err
    assert list(workspace.parent.iterdir()) == [workspace]


@pytest.mark.parametrize("robot", cli.ROBOTS)
@pytest.mark.parametrize(
    "options, enabled", [([], True), (["--environment", "yes"], True), (["--environment", "no"], False)]
)
def test_install_stages_and_retry(workspace, robot, options, enabled, monkeypatch, capsys):
    monkeypatch.setattr(cli, "check_host", lambda: None)
    commands = []
    monkeypatch.setattr(cli.Installer, "prepare_sources", lambda self: None)
    recorded = []
    monkeypatch.setattr(
        cli.Installer, "record_versions", lambda self: recorded.append(self.args.robot)
    )

    def run(self, *cmd, capture=False):
        assert cmd[1:4] == (self.workspace, "run", "--")
        assert self.env["GIT_TERMINAL_PROMPT"] == "0"
        assert self.env["PIP_NO_INPUT"] == "1"
        assert self.work == workspace.parent / "custom work"
        commands.append(cmd[4:])
        if len(commands) == 7:
            raise subprocess.CalledProcessError(2, cmd)

    monkeypatch.setattr(cli.Installer, "run", run)
    args = ["install", "--inherit-env", "--robot", robot, "--headless", "--non-interactive", *options]
    assert cli.main(args) == 1
    assert "Forge model" in capsys.readouterr().err
    assert len(commands) == 7
    assert cli.main(args) == 0
    assert cli.main(args) == 0
    assert recorded == [robot, robot]
    assert commands[7:17] == commands[17:]
    stages = commands[7:17]
    install = cli.Installer(cli.arguments(args))
    assert [cmd[0] for cmd in stages] == [sys.executable] * 2 + [install.python] * 8
    assert [cmd[2] for cmd in stages] == [
        "plan",
        "configure",
        "doctor",
        "doctor",
        "plan",
        "configure",
        "forge",
        "configure",
        "build",
        "doctor",
    ]
    assert [cmd[2] for cmd in stages if "--environment" in cmd] == (["configure"] if enabled else [])
    assert stages[2][1] == install.workspace
    assert stages[0][-1] == install.runtime
    assert stages[4][-1] == install.forge
    assert all(cmd[1] == install.cli for cmd in stages[6:])
    assert [cmd[2] for cmd in stages if "--headless" in cmd] == ["configure", "build"]


@pytest.mark.parametrize("robot", cli.ROBOTS)
def test_smoke_checks_installed_arm_before_starting(workspace, robot, monkeypatch, capsys):
    args = ["test", "--robot", robot, "--smoke"]
    installer = cli.Installer(cli.arguments(args))
    assert cli.main(args) == 1
    assert f"./install.sh --robot {robot}" in capsys.readouterr().err
    installer.python.parent.mkdir(parents=True)
    installer.python.touch()
    monkeypatch.setattr(cli.Installer, "prepare_sources", lambda self: None)
    commands = []

    def run(self, *cmd, capture=False):
        assert cmd[1:6] == (self.workspace, "run", "--", installer.python, installer.cli)
        commands.append(cmd[6:])

    monkeypatch.setattr(cli.Installer, "run", run)
    assert cli.main(args) == 0
    assert commands == [("doctor",), ("smoke", "--verify-motion")]


def git(directory, *args):
    return subprocess.check_output(
        [
            "git",
            "-C",
            directory,
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.org",
            *args,
        ],
        text=True,
    ).strip()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


@pytest.fixture
def pinned_workspace(workspace, request):
    # A single small Git repository serves as all the upstream sources. The
    # export tool reads the fixture recipes, which are JSON (a YAML subset).
    upstream = workspace.parent / "upstream"
    upstream.mkdir()
    git(upstream, "init", "-q", "-b", "main")
    exporter = upstream / "recipes/tools/export_recipe_json.rb"
    exporter.parent.mkdir(parents=True)
    exporter.write_text("puts File.read(ARGV.fetch(0))")
    write_json(
        upstream / "catalog/foundation-components.json",
        {"components": {"core": {"source": "../core", "repository": str(upstream)}}},
    )
    (upstream / "MUJOCO_VERSION.txt").write_text("3.16.0\n")
    git(upstream, "add", ".")
    git(upstream, "commit", "-qm", "verified revision")
    pin = git(upstream, "rev-parse", "HEAD")
    git(upstream, "commit", "--allow-empty", "-qm", "upstream keeps moving")
    robot = getattr(request, "param", "fr5")
    installer = cli.Installer(cli.arguments(["install", "--robot", robot]))
    write_json(
        workspace / "sources/models" / robot / "source.yaml",
        {"repo": str(upstream), "revision": pin},
    )

    def spec(override, revision="main"):
        return {
            "root": {"override_env": override},
            "source": {"url": str(upstream), "revision": revision},
        }

    write_json(
        workspace / "versions/standalone.json",
        {
            cli.COMPOSER: pin,
            "foundation": {"core": pin},
            "runtime": {"url": str(upstream), "revision": pin},
            "recipe": {"hakoniwa-mujoco-robots": pin, "hakoniwa-mbody-registry": pin},
        },
    )
    write_json(
        installer.runtime,
        {
            "foundation_requirements": {"core": {"source": {"revision": pin}}},
            "recipe_local_requirements": {
                cli.COMPOSER: spec("HAKONIWA_COMPOSER"),
                "hakoniwa-mujoco-robots": spec("HAKONIWA_MUJOCO_ROBOTS_ROOT"),
                cli.RUNTIME: spec("HAKONIWA_ROBOT_RUNTIME_ROOT"),
            },
        },
    )
    write_json(
        installer.forge,
        {
            "recipe_local_requirements": {
                "hakoniwa-mbody-registry": spec("HAKONIWA_MBODY_REGISTRY_ROOT")
            }
        },
    )
    (installer.forge.parent / "model-forge-requirements.txt").write_text("PyYAML==6.0.3\n")
    git(workspace, "init", "-q", "-b", "pr")
    git(workspace, "add", ".")
    git(workspace, "commit", "-qm", "arm checkout under test")
    return installer, upstream, pin


def test_pins_all_sources_and_records_installed_versions(pinned_workspace, monkeypatch):
    installer, upstream, pin = pinned_workspace
    installer.prepare_sources()
    assert len(installer.sources) == 5
    assert git(upstream, "rev-parse", "HEAD") != pin
    assert all(git(path, "rev-parse", "HEAD") == pin for path, _, _ in installer.sources.values())
    assert installer.composer == upstream.parent / cli.COMPOSER
    receipt = installer.work / "foundation/install/share/hakoniwa/receipts/core.yaml"
    with pytest.raises(RuntimeError, match="missing receipt"):
        installer.record_versions()
    write_json(receipt, {"component": {"id": "core", "source_revision": pin}})
    monkeypatch.setattr(installer, "verify_mujoco", lambda: "3.16.0")
    installer.record_versions()
    result = json.loads((installer.work / "standalone-versions.json").read_text())
    assert result["robot"] == "fr5"
    assert result["mujoco"] == "3.16.0"
    assert result["model_source"] == {"revision": pin, "url": str(upstream)}
    assert result["repositories"][cli.RUNTIME] == {"revision": pin, "url": str(upstream)}
    assert git(cli.ROOT, "branch", "--show-current") == "pr"
    assert result["robot_arm"] == git(cli.ROOT, "rev-parse", "HEAD")
    monkeypatch.setattr(cli.Installer, "clone", lambda *args: pytest.fail("unexpected clone"))
    cli.Installer(installer.args).prepare_sources()
    stale = git(upstream, "rev-parse", "HEAD")
    smoke = cli.Installer(cli.arguments(["test", "--robot", "fr5", "--smoke"]))
    smoke.prepare_sources()
    result["repositories"][cli.RUNTIME]["revision"] = stale
    write_json(installer.report, result)
    with pytest.raises(RuntimeError, match=f"fr5: {cli.RUNTIME} .*expected .*{pin}.*got .*{stale}"):
        cli.Installer(smoke.args).prepare_sources()
    write_json(receipt, {"component": {"id": "core", "source_revision": stale}})
    with pytest.raises(RuntimeError, match=f"fr5: core .*expected {pin}, got {stale}"):
        cli.Installer(installer.args).prepare_sources()


@pytest.mark.parametrize("name", [cli.COMPOSER, "core", "hakoniwa-mujoco-robots", cli.RUNTIME])
def test_incompatible_siblings_are_protected(pinned_workspace, name, monkeypatch):
    installer, upstream, pin = pinned_workspace
    sibling = upstream.parent / name
    git(upstream, "clone", "-q", upstream, sibling)
    git(sibling, "switch", "-q", "-c", "development")
    if name == "core":
        git(sibling, "checkout", "-q", "--detach", pin)
    (sibling / "MUJOCO_VERSION.txt").write_text("local changes")
    before = git(sibling, "rev-parse", "HEAD")
    installer.prepare_sources()
    isolated = installer.sources[name][0]
    assert isolated.is_relative_to(installer.work)
    assert git(isolated, "rev-parse", "HEAD") == pin
    if name == "core":
        assert installer.composer == upstream.parent / cli.COMPOSER
        assert isolated.parent == Path(installer.env["HAKONIWA_FOUNDATION_SOURCE_ROOT"])
    assert git(sibling, "rev-parse", "HEAD") == before
    assert (sibling / "MUJOCO_VERSION.txt").read_text() == "local changes"
    if name == cli.RUNTIME:
        assert git(sibling, "branch", "--show-current") == "development"
        monkeypatch.setenv("HAKONIWA_ROBOT_RUNTIME_ROOT", str(sibling))
        installer.args.inherit_env = True
        with pytest.raises(
            RuntimeError,
            match=f"fr5: {name}: expected {pin}, got {before}.*HAKONIWA_ROBOT_RUNTIME_ROOT",
        ):
            cli.Installer(installer.args).prepare_sources()


def test_invalid_or_missing_override_is_never_created(pinned_workspace, monkeypatch):
    installer, upstream, pin = pinned_workspace
    path = upstream.parent / "explicit"
    monkeypatch.setenv("HAKONIWA_COMPOSER", str(path))
    installer.args.inherit_env = True
    with pytest.raises(RuntimeError, match="HAKONIWA_COMPOSER"):
        cli.Installer(installer.args).prepare_sources()
    assert not path.exists()


def test_smoke_does_not_fetch_missing_sources(pinned_workspace, monkeypatch):
    installer, _, pin = pinned_workspace
    write_json(
        installer.work / "foundation/install/share/hakoniwa/receipts/core.yaml",
        {"component": {"id": "core", "source_revision": pin}},
    )
    installer.args.action = "test"
    monkeypatch.setattr(installer, "clone", lambda *args: pytest.fail("unexpected download"))
    with pytest.raises(RuntimeError, match=f"fr5: {cli.COMPOSER}: expected {pin}"):
        installer.prepare_sources()


def test_retained_fr5_model_cannot_silently_change_revision(pinned_workspace):
    installer, upstream, pin = pinned_workspace
    stale = git(upstream, "rev-parse", "HEAD")
    write_json(installer.report, {"robot": "fr5", "model_source": {"url": str(upstream), "revision": stale}})
    with pytest.raises(RuntimeError, match=f"fr5: model source.*{pin}.*{stale}"):
        installer.prepare_sources()


@pytest.mark.parametrize("pinned_workspace", cli.ROBOTS, indirect=True)
def test_smoke_checks_model_source_before_starting(pinned_workspace, monkeypatch, capsys):
    installer, upstream, pin = pinned_workspace
    robot = installer.args.robot
    installer.prepare_sources()
    write_json(
        installer.work / "foundation/install/share/hakoniwa/receipts/core.yaml",
        {"component": {"id": "core", "source_revision": pin}},
    )
    installer.python.parent.mkdir(parents=True)
    installer.python.touch()
    monkeypatch.setattr(installer, "verify_mujoco", lambda: "3.16.0")
    installer.record_versions()
    stages = []
    monkeypatch.setattr(cli.Installer, "inside", lambda self, stage, *args: stages.append(stage))
    smoke = ["test", "--robot", robot, "--smoke"]
    assert cli.main(smoke) == 0
    assert stages == ["Arm doctor", "Motion smoke test"]
    stages.clear()

    catalog = cli.ROOT / "sources/models" / robot / "source.yaml"
    new_pin = git(upstream, "rev-parse", "HEAD")
    for repo, revision in ((str(upstream), new_pin), ("another-repo", pin)):
        write_json(catalog, {"repo": repo, "revision": revision})
        assert cli.main(smoke) == 1
        error = capsys.readouterr().err
        assert f"{robot}: model source" in error
        assert repo in error and revision in error and str(upstream) in error and pin in error
        assert not stages

        if robot != "fr5":
            # These arms fetch fresh inputs on reinstall and can change pins in place.
            cli.Installer(installer.args).prepare_sources()


def test_smoke_requires_a_successful_install_report(pinned_workspace):
    installer, _, pin = pinned_workspace
    installer.prepare_sources()
    write_json(
        installer.work / "foundation/install/share/hakoniwa/receipts/core.yaml",
        {"component": {"id": "core", "source_revision": pin}},
    )
    smoke = cli.Installer(cli.arguments(["test", "--robot", "fr5", "--smoke"]))
    with pytest.raises(RuntimeError, match="install.sh --robot fr5"):
        smoke.prepare_sources()


@pytest.mark.parametrize("field", ["url", "revision"])
def test_reject_runtime_recipe_drift(pinned_workspace, field):
    installer, _, _ = pinned_workspace
    data = json.loads(installer.runtime.read_text())
    data["recipe_local_requirements"][cli.RUNTIME]["source"][field] = "unexpected"
    write_json(installer.runtime, data)
    with pytest.raises(RuntimeError, match=f"{cli.RUNTIME}: expected .*got unexpected"):
        installer.prepare_sources()


def test_reject_foundation_recipe_drift_before_checkout(pinned_workspace):
    installer, _, _ = pinned_workspace
    data = json.loads(installer.runtime.read_text())
    data["foundation_requirements"]["core"]["source"]["revision"] = "unexpected"
    write_json(installer.runtime, data)
    with pytest.raises(RuntimeError, match="core: expected .*got unexpected"):
        installer.prepare_sources()
    assert not installer.sources


def test_runtime_must_be_pinned(pinned_workspace):
    installer, _, _ = pinned_workspace
    path = cli.ROOT / "versions/standalone.json"
    data = json.loads(path.read_text())
    data["runtime"]["revision"] = "main"
    write_json(path, data)
    with pytest.raises(
        RuntimeError, match=f"fr5: {cli.RUNTIME}: expected a full commit SHA, got main"
    ):
        installer.prepare_sources()


@pytest.mark.parametrize("system", ["Linux", "Darwin"])
def test_native_and_python_mujoco_must_match(pinned_workspace, monkeypatch, system):
    monkeypatch.setattr(cli.platform, "system", lambda: system)
    installer, upstream, pin = pinned_workspace
    installer.sources["hakoniwa-mujoco-robots"] = (upstream, str(upstream), pin)
    linked = "3.15.0"
    installed = "3.15.1"

    def run(*cmd, capture):
        if system == "Darwin" and cmd[:2] == ("otool", "-L"):
            return f"\t@rpath/mujoco.framework/Versions/A/libmujoco.{linked}.dylib (compatibility version 1.0.0)"
        if system == "Linux" and cmd[:2] == ("readelf", "-d"):
            return f"Shared library: [libmujoco.so.{linked}]"
        assert cmd[0] == installer.python
        return installed

    monkeypatch.setattr(installer, "run", run)
    with pytest.raises(RuntimeError, match="fr5: linked MuJoCo: expected 3.16.0, got 3.15.0"):
        installer.verify_mujoco()
    linked = "3.16.0"
    assert installer.verify_mujoco() == linked
    (installer.forge.parent / "model-forge-requirements.txt").write_text("mujoco==3.16.0\n")
    with pytest.raises(RuntimeError, match="fr5: Python MuJoCo: expected 3.16.0, got 3.15.1"):
        installer.verify_mujoco()
    installed = linked
    assert installer.verify_mujoco() == linked


def test_windows_shared_runtime(workspace, monkeypatch):
    from shared_install import NativeRuntime, prepare, windows_identity

    monkeypatch.setattr(cli.platform, "system", lambda: "Windows")
    root = workspace.parent / "shared"
    inst = cli.Installer(cli.arguments(["install", "--shared-root", str(root)]))
    prepare(inst)
    runtime = NativeRuntime(workspace, inst)
    assert len(runtime.key) == 24 and runtime.asset.suffix == ".exe"
    runtime.asset.parent.mkdir(parents=True)
    runtime.asset.write_bytes(b"asset")
    with pytest.raises(RuntimeError, match="Incomplete"):
        runtime.link_asset()
    dll = runtime.asset.with_name("mujoco.dll")
    dll.write_bytes(b"version1")
    runtime.link_asset()
    runtime.publish()
    assert not runtime.link.is_symlink() and runtime.link.read_bytes() == b"asset"
    assert runtime.reusable()
    dll.write_bytes(b"version2")
    assert not runtime.reusable()
    runtime.link_asset()
    assert runtime.link.with_name(dll.name).read_bytes() == b"version2"
    inst.args.headless = True
    assert NativeRuntime(workspace, inst).directory != runtime.directory
    for name in ("VCToolsVersion", "VSCMD_ARG_TGT_ARCH", "VCPKG_DEFAULT_TRIPLET"):
        assert windows_identity({name: "a"}) != windows_identity({name: "b"})


def test_windows_requires_explicit_vcpkg(workspace, monkeypatch):
    import standalone_windows as windows

    root = workspace / "vcpkg"
    monkeypatch.delenv("VCPKG_ROOT", raising=False)
    with pytest.raises(RuntimeError, match="VCPKG_ROOT"):
        windows.check_vcpkg()
    monkeypatch.setenv("VCPKG_ROOT", str(root))
    for file in ("vcpkg.exe", "scripts/buildsystems/vcpkg.cmake"):
        path = root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    with pytest.raises(RuntimeError, match="boost-asio:x64-windows.*glfw3:x64-windows"):
        windows.check_vcpkg()
    for header in ("boost/asio.hpp", "boost/beast.hpp", "GLFW/glfw3.h"):
        path = root / "installed/x64-windows/include" / header
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    assert windows.check_vcpkg() == root


@pytest.mark.parametrize("robot", cli.ROBOTS)
def test_windows_install_registers_toolchain_first(robot, monkeypatch, tmp_path):
    monkeypatch.setenv("VisualStudioVersion", "18.0")
    monkeypatch.setattr(cli.platform, "system", lambda: "Windows")
    install = cli.Installer(cli.arguments(["install", "--robot", robot, "--headless", "--work-dir", str(tmp_path)]))
    install.vcpkg = Path("vcpkg")
    calls = []
    monkeypatch.setattr(install, "run", lambda *cmd: calls.append(cmd))
    monkeypatch.setattr(install, "record_versions", lambda: None)
    install.install()
    assert calls[0] == (
        sys.executable,
        install.composer / "tools/foundation.py",
        "toolchain",
        "--recipe-id",
        f"{robot}-joint-trajectory-control",
        "--vcpkg-root",
        install.vcpkg,
    )
    assert install.python == install.work / "foundation/install/python/Scripts/python.exe"
    assert calls[-1][4] == install.python
    assert install.env["CMAKE_GENERATOR"] == "Visual Studio 18 2026"
    data = yaml.safe_load(install.runtime.read_text())
    capabilities = data["foundation_requirements"]["hakoniwa-core-pro"]["capabilities"]
    assert capabilities["callback_assets_shared"] and capabilities["core_shared"]


def test_windows_checks_executable_import_and_local_dll(tmp_path):
    import standalone_windows as windows

    binary = tmp_path / "robot-arm-hakoniwa-asset.exe"
    dll = binary.with_name("mujoco.dll")
    imports = "other_mujoco.dll"

    def run(*cmd, capture):
        assert capture
        if cmd[0] == "dumpbin.exe":
            assert cmd[-1] == binary
            return imports
        assert cmd[-1] == dll and "mj_versionString" in cmd[-2]
        return "3.16.0\n"

    with pytest.raises(RuntimeError, match="does not import"):
        windows.mujoco_version(binary, run)
    imports = "    MUJOCO.dll\r\n"
    with pytest.raises(RuntimeError, match="Missing runtime DLL"):
        windows.mujoco_version(binary, run)
    dll.touch()
    assert windows.mujoco_version(binary, run) == "3.16.0"


def test_windows_preflight_preserves_existing_toolchain(workspace, monkeypatch):
    import standalone_windows as windows

    monkeypatch.setattr(windows.sysconfig, "get_platform", lambda: "win-amd64")
    monkeypatch.setattr(windows.sysconfig, "get_path", lambda name: str(workspace))
    (workspace / "Python.h").touch()
    monkeypatch.setattr(windows.shutil, "which", lambda name: name)
    monkeypatch.setattr(windows.subprocess, "check_output", lambda *a, **kw: "cmake version 3.31")
    monkeypatch.setattr(windows, "check_vcpkg", lambda: workspace / "vcpkg")
    monkeypatch.setenv("VSCMD_ARG_TGT_ARCH", "x86")
    with pytest.raises(RuntimeError, match="Developer PowerShell"):
        windows.check_host(workspace)
    monkeypatch.setenv("VSCMD_ARG_TGT_ARCH", "x64")
    monkeypatch.setenv("VisualStudioVersion", "18.0")
    with pytest.raises(RuntimeError, match="CMake >= 4.2"):
        windows.check_host(workspace)
    monkeypatch.setenv("VisualStudioVersion", "17.0")
    assert windows.check_host(workspace) == workspace / "vcpkg"
    config = workspace / "foundation/config/toolchain.json"
    original = {"schema_version": 1, "vcpkg_root": str(workspace / "other")}
    write_json(config, original)
    with pytest.raises(RuntimeError, match="HAKONIWA_WORK_DIR"):
        windows.check_host(workspace)
    assert json.loads(config.read_text()) == original


@pytest.mark.parametrize("robot", cli.ROBOTS)
@pytest.mark.parametrize("ros", [[], ["--ros2", "jazzy"]])
def test_control_lifecycle(workspace, robot, ros, monkeypatch, capsys):
    args = ["run", "--robot", robot, *ros]
    inst = cli.Installer(cli.arguments([*args, "start"]))
    assert cli.main([*args, "start"]) == 1
    assert f"./install.sh --robot {robot}" in capsys.readouterr().err
    inst.python.parent.mkdir(parents=True)
    inst.python.touch()
    inst.report.write_text(json.dumps({"robot": robot, "ros2": inst.args.ros2}))
    calls = []
    if ros:
        def validate(config, *, require_headless):
            assert config.robot == robot
            assert not require_headless
            calls.append("virtual")

        monkeypatch.setattr("recipe.ros2_smoke.validate_install", validate)
    monkeypatch.setattr(cli.Installer, "prepare_sources", lambda self: calls.append("verify"))
    monkeypatch.setattr(cli.Installer, "run", lambda self, *cmd, capture=False: calls.append(cmd))

    assert cli.main([*args, "start"]) == 0
    assert calls[:-2] == (["verify", "virtual"] if ros else ["verify"])
    assert [cmd[-2:] for cmd in calls[-2:]] == [(inst.cli, "doctor"), (inst.cli, "start")]
    calls.clear()
    assert cli.main([*args, "status"]) == 1
    assert "No launcher session" in capsys.readouterr().err
    session = inst.work / f"recipes/{robot}-joint-trajectory-control/runtime/launcher-session.json"
    session.parent.mkdir(parents=True)
    session.touch()
    for command in ("status", "stop"):
        assert cli.main([*args, command]) == 0
    ctl = (inst.python, "-I", "-B", "-m", "hakoniwa_pdu.apps.launcher.hako_launcher_ctl")
    assert calls == [(*ctl, "status", session), (*ctl, "terminate", session)]


@pytest.mark.parametrize("operation", ["status", "stop"])
@pytest.mark.parametrize("report", [{"robot": "fr5"}, {"robot": "nova5", "ros2": "jazzy"}, {}])
def test_controls_refuse_another_installation(workspace, operation, report, monkeypatch, capsys):
    args = ["run", operation]
    inst = cli.Installer(cli.arguments(args))
    inst.python.parent.mkdir(parents=True)
    inst.python.touch()
    inst.report.write_text(json.dumps(report))
    monkeypatch.setattr(cli.Installer, "run", lambda *args: pytest.fail("unexpected control"))
    assert cli.main(args) == 1
    assert "HAKONIWA_WORK_DIR" in capsys.readouterr().err


def test_start_failure_does_not_terminate_existing_session(workspace, monkeypatch, capsys):
    args = ["run", "--robot", "so101", "start"]
    inst = cli.Installer(cli.arguments(args))
    inst.python.parent.mkdir(parents=True)
    inst.python.touch()
    inst.report.touch()
    monkeypatch.setattr(cli.Installer, "prepare_sources", lambda self: None)
    calls = []

    def run(self, *cmd):
        calls.append(cmd[-1])
        if cmd[-1] == "start":
            raise subprocess.CalledProcessError(2, cmd)

    monkeypatch.setattr(cli.Installer, "run", run)
    assert cli.main(args) == 1
    assert calls == ["doctor", "start"]
    assert "./run.sh --robot so101 status" in capsys.readouterr().err


@pytest.mark.parametrize("args", [["install"], ["run", "start"], ["test", "--smoke"]])
def test_environment_isolation(workspace, monkeypatch, capsys, args):
    for key in ("HAKONIWA_COMPOSER", "HAKONIWA_WORKSPACE_ROOT", "HAKO_TEST", "HAKONIWA_ROS2_WS"):
        monkeypatch.setenv(key, "stale-value")
    inst = cli.Installer(cli.arguments([*args, "--robot", "fr5", "--ros2", "jazzy"]))
    assert inst.work == workspace.parent / "work-ros2/fr5"
    assert inst.ros.workspace == inst.work / "ros2"
    assert "stale-value" not in inst.env.values()
    warning = capsys.readouterr().err
    assert "HAKONIWA_COMPOSER" in warning and "stale-value" not in warning
    custom = cli.Installer(cli.arguments([*args, "--inherit-env", "--work-dir", "my work"]))
    assert custom.work == workspace.parent / "my work"
    assert custom.env["HAKONIWA_COMPOSER"] == "stale-value"


def test_doctor_requires_existing_install_without_fetch(workspace, monkeypatch):
    monkeypatch.setattr(cli.Installer, "clone", lambda *a: pytest.fail("unexpected clone"))
    args = ["install", "--doctor"]
    inst = cli.Installer(cli.arguments(args))
    assert cli.main(args) == 1
    assert not inst.work.exists()
    inst.python.parent.mkdir(parents=True)
    inst.python.touch()
    write_json(inst.report, {"robot": "nova5"})
    calls = []
    monkeypatch.setattr(cli.Installer, "prepare_sources", lambda self: calls.append(self.args.action))
    monkeypatch.setattr(cli.Installer, "verify_mujoco", lambda self: calls.append("version"))
    monkeypatch.setattr(cli.Installer, "inside", lambda self, *cmd: calls.append(cmd[-1]))
    assert cli.main(args) == 0
    assert calls == ["doctor", "version", "doctor"]
    with pytest.raises(SystemExit):
        cli.arguments([*args, "--clean"])


def test_clean_only_stopped_matching_build(workspace, monkeypatch):
    inst = cli.Installer(cli.arguments(["install", "--clean"]))
    build = inst.session.parents[1] / "build"
    build.mkdir(parents=True)
    write_json(inst.report, {"robot": "fr5"})
    with pytest.raises(RuntimeError, match="installed robot"):
        inst.clean_build()
    write_json(inst.report, {"robot": "nova5"})
    with pytest.raises(RuntimeError, match="Unrecognized"):
        inst.clean_build()
    (build / "CMakeCache.txt").touch()
    write_json(inst.session, {})
    monkeypatch.setattr(inst, "session_command", lambda *a, **kw: '{"state":"RUNNING"}')
    with pytest.raises(RuntimeError, match="Stop"):
        inst.clean_build()
    assert build.exists()
    monkeypatch.setattr(inst, "session_command", lambda *a, **kw: '{"state":"TERMINATED"}')
    inst.clean_build()
    assert not build.exists()
    assert inst.session.exists() and inst.report.exists()
    build.symlink_to(workspace, target_is_directory=True)
    with pytest.raises(RuntimeError, match="redirected"):
        inst.clean_build()


@pytest.mark.parametrize("robot", cli.ROBOTS)
@pytest.mark.parametrize("filename", [
    "forge.py", "actuator.yaml", "contact-excludes.yaml",
    "config/actuator/runtime-limit-overrides.yaml", "config/actuator/joint/joint1.json",
])
def test_robot_forge_inputs_invalidate_model_and_launcher(workspace, robot, filename):
    from install_state import inputs

    inst = cli.Installer(cli.arguments(["install", "--robot", robot]))
    path = inst.forge.parent / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("before")
    before = inputs(workspace, inst)
    path.write_text("after")
    after = inputs(workspace, inst)
    assert {name for name in before if before[name] != after[name]} == {"forge", "configure"}


@pytest.mark.parametrize(("relative", "expected"), [
    ("foundation/install/lib/libhakoniwa_pdu_endpoint_core_callback.so", "foundation"),
    ("foundation/install/bin/hako-cmd", "foundation"),
    ("foundation/install/bin/endpoint.dll", "foundation"),
    ("foundation/install/python/pyvenv.cfg", "foundation"),
    ("foundation/install/python/lib/python3.12/site-packages/mujoco/__init__.py", "foundation"),
    ("foundation/install/python/Lib/site-packages/mujoco/__init__.py", "foundation"),
    ("model-forge/fr5/normalized/arm.urdf", "forge"),
    ("recipes/fr5-joint-trajectory-control/build/_deps/mujoco_precompiled-src/lib/libmujoco.so", "runtime"),
    ("profiles/activate-host-hako.bash", "configure"),
    ("profiles/activate-host-ros-bridge.bash", "configure"),
])
def test_missing_or_changed_installed_files(workspace, relative, expected):
    from install_state import Plan

    inst = cli.Installer(cli.arguments(["install", "--robot", "fr5"]))
    recipe = inst.work / "recipes" / inst.runtime.stem
    artifact = inst.work / relative
    for path in (inst.python, recipe / "config/launcher.json", recipe / "build/bin/asset",
                 inst.work / "model-forge/fr5/install/model.xml", artifact):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    write_json(inst.report, {"robot": "fr5"})
    plan = Plan(workspace, inst)
    plan.publish(workspace, inst)
    assert not Plan(workspace, inst).steps
    required = {
        "foundation": set(plan.inputs),
        "forge": {"forge", "configure"},
        "configure": {"configure"},
        "runtime": {"runtime"},
    }[expected]
    artifact.write_text("replaced")
    assert Plan(workspace, inst).steps == required
    artifact.unlink()
    assert Plan(workspace, inst).steps == required


def test_installer_validates_limits_without_changing_forge_inputs(workspace, monkeypatch):
    from install_state import Plan

    monkeypatch.setenv("HAKO_ARM_CHECK_JOINT_LIMITS", "0")
    inst = cli.Installer(cli.arguments(["install", "--inherit-env"]))
    urdf = workspace / "arm.urdf"
    urdf.write_text(
        '<robot><joint name="j" type="revolute"><limit lower="-1" upper="1"/></joint></robot>'
    )
    config = inst.forge.parent / "config/actuator"
    joint = config / "joint/j.json"
    write_json(joint, {"spec": {"type": "position", "joint_name": "j",
                                "limit": {"lower": -1, "upper": 1}}})
    override = config / "runtime-limit-overrides.yaml"
    override.write_text("limits: {j: {lower: -0.5, upper: 0.5}}")
    plan = Plan(workspace, inst)
    before = joint.read_bytes()
    result = subprocess.run(
        [sys.executable, TOOLS / "sync_arm_joint_limits.py", urdf,
         "--runtime-config-dir", joint.parent, "--runtime-limit-overrides", override],
        env=inst.env, text=True, capture_output=True,
    )
    assert result.returncode == 1 and "Runtime limit" in result.stderr
    assert joint.read_bytes() == before
    joint.write_text("concurrent edit")
    with pytest.raises(RuntimeError, match="inputs changed"):
        plan.publish(workspace, inst)


def test_install_diff_and_recovery(workspace, monkeypatch):
    args = ["install", "--headless"]
    inst = cli.Installer(cli.arguments(args))
    recipe = inst.work / "recipes" / inst.runtime.stem
    model = inst.work / "model-forge/nova5/install/model.xml"
    binary = recipe / "build/bin/asset"
    for path in (inst.python, model, binary, recipe / "config/launcher.json"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    calls = []
    monkeypatch.setattr(inst, "inside", lambda stage, *a, **kw: calls.append(stage))
    monkeypatch.setattr(inst, "record_versions", lambda: write_json(inst.report, {"robot": "nova5"}))
    inst.install()
    assert "Build runtime" in calls
    state = inst.work / "install-state.json"
    previous = state.read_bytes()
    (workspace / "README.md").touch()
    calls.clear()
    inst.install()
    assert calls == ["Workspace doctor", "Runtime doctor", "Arm doctor"]
    calls.clear()
    inst.args.environment = "no"
    inst.args.dry_run = True
    inst.install()
    assert not calls and state.read_bytes() == previous
    inst.args.dry_run = False
    inst.install()
    assert "Configure launcher" in calls and "Build runtime" not in calls
    calls.clear()
    (workspace / "src").mkdir()
    (workspace / "src/local.cpp").write_text("changed")
    inst.install()
    assert "Build runtime" in calls and "Forge model" not in calls
    model.write_text("changed")
    calls.clear()
    inst.install()
    assert "Forge model" in calls and "Build runtime" not in calls
    binary.unlink()
    calls.clear()
    with pytest.raises(RuntimeError, match="Missing installed"):
        inst.install()
    assert "Build runtime" in calls and not state.exists()
    binary.touch()
    inst.install()
    inst.args.force = True
    calls.clear()
    inst.install()
    assert {"Forge model", "Build runtime", "Runtime configure"} <= set(calls)


def test_dry_run_without_installation(workspace, monkeypatch):
    monkeypatch.setattr(cli, "check_host", lambda: None)
    assert cli.main(["install", "--dry-run"]) == 0
    assert not (workspace.parent / "work-standalone").exists()


def test_separate_foundation_root(pinned_workspace):
    installer, upstream, pin = pinned_workspace
    key = "HAKONIWA_FOUNDATION_SOURCE_ROOT"
    installer.env[key] = "relative"
    with pytest.raises(RuntimeError, match=key):
        installer.prepare_sources()
    root = upstream.parent / "custom"
    root.mkdir()
    installer.env[key] = str(root)
    installer.prepare_sources()
    assert installer.sources["core"][0] == root / "core"
    assert not (upstream.parent / "core").exists()
    assert installer.composer == upstream.parent / cli.COMPOSER


def test_update_switches_only_after_success_and_keeps_old_checkout(pinned_workspace, monkeypatch):
    inst, upstream, pin = pinned_workspace
    inst.prepare_sources()
    receipt = inst.work / "foundation/install/share/hakoniwa/receipts/core.yaml"
    write_json(receipt, {"component": {"id": "core", "source_revision": pin}})
    monkeypatch.setattr(inst, "verify_mujoco", lambda: "3.16.0")
    inst.record_versions()
    assert inst.update_target() is inst
    old_runtime = inst.sources[cli.RUNTIME][0]
    path = cli.ROOT / "versions/standalone.json"
    pins = json.loads(path.read_text())
    pins["runtime"]["revision"] = git(upstream, "rev-parse", "HEAD")
    write_json(path, pins)
    target = inst.update_target()
    assert target.work.parent == inst.work / "generations"
    assert not target.work.exists()
    target.prepare_sources()
    assert git(old_runtime, "rev-parse", "HEAD") == pin
    assert target.sources[cli.RUNTIME][0].is_relative_to(target.work)
    with pytest.raises(FileNotFoundError):
        inst.activate(target)
    assert cli.Installer(inst.args).work == inst.work
    write_json(target.work / receipt.relative_to(inst.work), json.loads(receipt.read_text()))
    monkeypatch.setattr(target, "verify_mujoco", lambda: "3.16.0")
    target.record_versions()
    inst.activate(target)
    for args in (["run", "stop"], ["test", "--smoke"], ["install", "--update"]):
        selected = cli.Installer(cli.arguments([*args, "--robot", "fr5"]))
        assert selected.work == target.work
    assert selected.update_target() is selected
    assert inst.report.exists()
    write_json(inst.pointer, {"generation": "../../outside"})
    with pytest.raises(ValueError, match="Invalid generation"):
        cli.Installer(inst.args)


@pytest.mark.skipif(sys.platform == "win32", reason="shared workspace uses POSIX locks")
def test_shared_runtime_reuse_and_isolation(workspace, monkeypatch):
    from shared_install import exclusive, prepare

    root = workspace.parent / "shared"
    args = ["--shared-root", str(root)]
    with exclusive(root), pytest.raises(RuntimeError, match="in use"):
        with exclusive(root):
            pytest.fail("unexpected second lock")

    builds = []

    def install(robot, *flags):
        inst = cli.Installer(cli.arguments(["install", "--robot", robot, *args, *flags]))
        prepare(inst)
        recipe = inst.work / "recipes" / inst.runtime.stem
        for path in (inst.python, inst.work / "model-forge" / robot / "install/model.xml",
                     recipe / "config/launcher.json"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()

        def inside(stage, *cmd, **kwargs):
            if stage == "Build runtime":
                builds.append(robot)
                build = inst.work / "runtime" / inst.env["HAKO_ARM_SHARED_BUILD"]
                binary = build / "bin/robot-arm-hakoniwa-asset"
                binary.parent.mkdir(parents=True, exist_ok=True)
                binary.write_text("asset")

        monkeypatch.setattr(inst, "inside", inside)
        monkeypatch.setattr(inst, "record_versions", lambda: write_json(inst.report, {"robot": robot}))
        inst.install()
        inst.activate(inst)
        assert (inst.report.parent / "recipe/build/bin/robot-arm-hakoniwa-asset").is_file()
        return inst

    nova = install("nova5")
    fr = install("fr5")
    assert nova.work == fr.work and nova.report != fr.report
    assert nova.session != fr.session
    assert builds == ["nova5"]
    install("nova5")
    assert builds == ["nova5"]
    install("fr5", "--headless")
    assert builds == ["nova5", "fr5"]
    assert cli.Installer(cli.arguments(["run", "stop", *args])).work == nova.work
    cleanup = ["install", *args]
    obj = nova.work / "foundation/build/CMakeFiles/asset.dir/example.o"
    obj.parent.mkdir(parents=True)
    obj.touch()
    with exclusive(root):
        assert cli.main([*cleanup, "--clean-cache"]) == 1
    assert cli.main([*cleanup, "--clean-cache", "--dry-run"]) == 0
    assert obj.exists()
    assert cli.main([*cleanup, "--clean-cache"]) == 0
    assert not obj.exists() and fr.python.is_file()
    assert (nova.report.parent / "recipe/build/bin/robot-arm-hakoniwa-asset").is_file()
    write_json(fr.session, {})
    launcher_log = fr.session.with_suffix(".json.log")
    launcher_log.write_text("diagnostics")
    state = "RUNNING"
    monkeypatch.setattr(cli.Installer, "session_command",
                        lambda *a, **kw: json.dumps({"state": state}))
    assert cli.main([*cleanup, "--clean-common"]) == 1
    assert nova.report.exists() and fr.python.exists()
    state = "TERMINATED"
    assert cli.main([*cleanup, "--clean-common"]) == 0
    assert not nova.report.exists() and not fr.report.exists() and not fr.python.exists()
    install("fr5")
    install("nova5")
    assert builds == ["nova5", "fr5", "fr5"]
    edited = nova.work / "model-forge/nova5/build/manual.xml"
    edited.parent.mkdir(parents=True)
    edited.write_text("custom")
    install("nova5")
    model = fr.work / "model-forge/fr5/install/model.xml"
    model.write_text("manual edit")
    checkout = nova.work / "sources/local/.git"
    checkout.mkdir(parents=True)
    assert cli.main([*cleanup, "--clean-all", "--dry-run"]) == 0
    assert nova.report.exists()
    assert cli.main([*cleanup, "--clean-all"]) == 0
    assert checkout.exists() and model.read_text() == "manual edit"
    assert edited.read_text() == "custom"
    assert launcher_log.read_text() == "diagnostics"
    assert not nova.report.exists() and not fr.pointer.exists()
    install("nova5")
    assert builds[-1] == "nova5"
    with pytest.raises(ValueError, match="standalone POSIX"):
        cli.Installer(cli.arguments(["install", *args, "--ros2", "jazzy"]))


@pytest.mark.parametrize(("system", "options", "extra"), [
    ("Linux", [], ("excavator", "iiwa14")),
    ("Darwin", [], ("excavator", "iiwa14")),
    ("Windows", [], ()),
    ("Linux", ["--shared-root", "shared"], ()),
    ("Linux", ["--ros2", "jazzy"], ()),
    ("Linux", ["--ros2", "humble"], ()),
    ("Darwin", ["--gamepad"], ()),
])
def test_list_and_all_match_individual_installs(workspace, monkeypatch, capsys, system, options, extra):
    monkeypatch.setattr(cli.platform, "system", lambda: system)
    monkeypatch.setattr(cli.platform, "machine", lambda: "arm64" if system == "Darwin" else "x86_64")
    robots = ("nova5", "fr5", "so101", *extra)
    command = ["install", *options, "--headless", "--environment", "yes"]
    individual = [cli.arguments([*command, "--robot", robot]) for robot in robots]
    assert cli.main([*command, "--list"]) == 0
    rows = [line.split(maxsplit=2) for line in capsys.readouterr().out.splitlines()]
    assert rows == [[args.robot, "missing", str(cli.Installer(args).report.parent)] for args in individual]
    assert list(workspace.parent.iterdir()) == [workspace]

    visited = []
    monkeypatch.setattr(cli, "run_one", visited.append)
    assert cli.main([*command, "--all"]) == 0
    assert visited == individual
    if extra:
        assert [args.environment for args in visited] == ["yes", "yes", "yes", "no", "yes"]
        assert [cli.Installer(args).work for args in visited] == [
            workspace.parent / "work-standalone" / robot for robot in robots
        ]


def test_list_reads_existing_standalone_records(workspace, monkeypatch, capsys):
    monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
    base = workspace.parent / "work-standalone"
    for robot in ("excavator", "iiwa14"):
        write_json(base / robot / "standalone-versions.json", {"robot": robot})
    python = base / "excavator/foundation/install/python/bin/python"
    python.parent.mkdir(parents=True)
    python.touch()
    before = {path: path.stat().st_mtime_ns for path in base.rglob("*")}
    assert cli.main(["install", "--list"]) == 0
    rows = [line.split(maxsplit=2) for line in capsys.readouterr().out.splitlines()]
    assert rows[-2:] == [
        ["excavator", "recorded", str(base / "excavator")],
        ["iiwa14", "incomplete", str(base / "iiwa14")],
    ]
    assert {path: path.stat().st_mtime_ns for path in base.rglob("*")} == before


def test_all_doctor_stops_at_first_failure(monkeypatch):
    monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
    visited = []

    def check(args):
        visited.append((args.action, args.robot, args.environment))
        return int(args.robot == "excavator")

    monkeypatch.setattr(cli, "run_one", check)
    assert cli.main(["install", "--all", "--doctor"]) == 1
    assert visited == [("doctor", robot, "yes") for robot in cli.ROBOTS] + [("doctor", "excavator", "no")]


@pytest.mark.parametrize("option", ["--list", "--all"])
@pytest.mark.parametrize("extra", [
    ["--work-dir", "one"], ["--inherit-env"], ["--clean"], ["--sensors"],
    ["--rpc-service-config", "service.json", "--rpc-manifest", "providers.json"],
])
def test_multi_robot_options_reject_individual_settings(option, extra):
    with pytest.raises(SystemExit):
        cli.arguments(["install", option, *extra])


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX shared workspace")
def test_cleanup_rejects_unmanaged_and_redirected_targets(workspace):
    from shared_install import exclusive

    root = workspace.parent / "shared"
    args = ["install", "--shared-root", str(root), "--clean-all"]
    assert cli.main(args) == 1
    assert not root.exists()
    with pytest.raises(SystemExit):
        cli.main([*args, "--robot", "nova5"])
    with exclusive(root):
        work = root / "common" / ("1" * 24)
        work.mkdir(parents=True)
    assert cli.main(args) == 1
    write_json(work / ".arm-outputs.json", {
        "work": str(work), "models": {"nova5": None}, "runtimes": ["2" * 64],
    })
    (work / "foundation").symlink_to(workspace, target_is_directory=True)
    assert cli.main(args) == 1
    assert workspace.is_dir()


@pytest.mark.parametrize("scope", ["common", "all", "cache"])
def test_shared_cleanup_refuses_nested_bind_mount(workspace, monkeypatch, scope):
    import io
    import shared_cleanup
    from shared_install import exclusive

    root = workspace.parent / "shared root"
    work = root / "common" / ("a" * 24)
    with exclusive(root):
        mounted = work / "foundation/build/bind"
        mounted.mkdir(parents=True)
        data = mounted / "important"
        data.write_text("keep")
        report = root / "robots/fr5" / work.name / "standalone-versions.json"
        write_json(report, {"robot": "fr5"})
        write_json(work / ".arm-outputs.json", {
            "work": str(work), "models": {"fr5": None}, "runtimes": [],
        })
    escaped = str(mounted).replace(" ", r"\040")
    info = f"12 6 8:1 /data {escaped} rw - ext4 /dev/sda rw\n"
    monkeypatch.setattr(shared_cleanup.sys, "platform", "linux")
    monkeypatch.setattr(shared_cleanup, "open", lambda *a: io.BytesIO(info.encode()), raising=False)
    assert cli.main(["install", "--shared-root", str(root), f"--clean-{scope}"]) == 1
    assert report.is_file() and data.read_text() == "keep"


def test_mobile_excavator_uses_separate_standalone_workspace(workspace, monkeypatch):
    monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
    args = cli.arguments(["install", "--robot", "excavator", "--headless"])
    inst = cli.Installer(args)
    assert inst.work == workspace.parent / "work-standalone/excavator"
    assert args.environment == "no"
    assert inst.runtime.stem == "excavator-joint-trajectory-control"
    for options in (["--shared-root", "shared"], ["--ros2", "jazzy"]):
        with pytest.raises(SystemExit):
            cli.arguments(["install", "--robot", "excavator", *options])


def test_sensor_mode_and_restrictions():
    for extra in (["--robot", "fr5"], ["--robot", "so101", "--gamepad"], ["--all"],
                  ["--robot", "so101", "--ros2", "jazzy"], ["--robot", "so101", "--environment", "no"]):
        with pytest.raises(SystemExit):
            cli.arguments(["install", "--sensors", *extra])
    report = {"robot": "so101", "sensors": True}
    for command in (["run", "start"], ["test", "--smoke"]):
        args = [*command, "--robot", "so101"]
        cli.Installer(cli.arguments([*args, "--sensors"])).check_identity(report)
        with pytest.raises(RuntimeError, match="Sensor mode mismatch"):
            cli.Installer(cli.arguments(args)).check_identity(report)


def test_iiwa_only_supports_standalone():
    for extra in (["--ros2", "jazzy"], ["--shared-root", "shared"], ["--gamepad"]):
        with pytest.raises(SystemExit):
            cli.arguments(["install", "--robot", "iiwa14", *extra])
    assert "iiwa14" not in cli.ROBOTS
    args = cli.arguments(["test", "--robot", "iiwa14", "--sensors", "--smoke"])
    assert args.sensors and args.robot == "iiwa14"
    recipe = cli.Installer(args).runtime.parent
    assert json.loads((recipe / "asset-manifest.json").read_text())["model"] == "iiwa14.xml"
    assert json.loads((recipe / "demo-trajectory.json").read_text())["joint_names"] == [
        f"joint{i}" for i in range(1, 8)
    ]
