"""Check the host ROS installer plan without ROS or network access."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import install_ros2
import standalone


@pytest.fixture
def host(tmp_path, monkeypatch):
    for key in (
        "ROS_DISTRO",
        "AMENT_PREFIX_PATH",
        "HAKONIWA_WORKSPACE_ACTIVE",
        "VIRTUAL_ENV",
        "HAKONIWA_WORK_DIR",
        "HAKONIWA_ROS2_WS",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(standalone, "ROOT", tmp_path / "robot arm")
    monkeypatch.setattr(standalone, "check_host", lambda: None)
    monkeypatch.setattr(install_ros2, "ROS_PREFIX", tmp_path)
    monkeypatch.setattr(install_ros2.platform, "system", lambda: "Linux")
    return tmp_path


def installer(robot, distro="jazzy"):
    return standalone.Installer(
        standalone.arguments(
            ["install", "--robot", robot, "--ros2", distro, "--headless", "--non-interactive"]
        )
    )


@pytest.mark.parametrize(("distro", "python_version"), [("humble", (3, 10)), ("jazzy", (3, 12))])
def test_offline_check_distinguishes_dobot_packages(host, monkeypatch, capsys, distro, python_version):
    prefix = fake_ros_prefix(host, distro)
    probe = Mock(return_value=Mock(returncode=0))
    monkeypatch.setattr(install_ros2.subprocess, "run", probe)
    args = ["install", "--check", "--ros2", distro, "--robot"]
    assert standalone.main([*args, "fr5"]) == 0
    probe.assert_called_once()
    assert probe.call_args.args[0][0] == Path("/usr/bin/python3")
    assert f"sys.version_info[:2] != {python_version}" in probe.call_args.args[0][-1]
    probe.return_value.returncode = 1
    assert standalone.main([*args, "so101"]) == 1
    assert "python3-colcon-common-extensions" in capsys.readouterr().err
    assert standalone.main([*args, "nova5"]) == 1
    assert f"ros-{distro}-rosidl-default-generators" in capsys.readouterr().err
    assert list(host.iterdir()) == [prefix]
    probe.return_value.returncode = 0
    inst = installer("fr5", distro)
    inst.report.parent.mkdir(parents=True)
    inst.report.write_text(json.dumps({"robot": "fr5", "ros2": distro}))
    inst.ros.check_host()
    assert not inst.ros_work_identity.exists()
    other = "humble" if distro == "jazzy" else "jazzy"
    inst.report.write_text(json.dumps({"robot": "fr5", "ros2": other}))
    with pytest.raises(RuntimeError, match="ROS 2"):
        inst.ros.check_host()


def fake_ros_prefix(host, distro, *, dobot=False):
    prefix = host / distro
    prefix.mkdir()
    (prefix / "setup.bash").touch()
    packages = [
        "rclpy",
        "ros2cli",
        "ros2pkg",
        "ros2run",
        "sensor_msgs",
        "trajectory_msgs",
        "geometry_msgs",
        "std_msgs",
    ]
    if dobot:
        packages.extend([
            "ament_cmake", "rclcpp", "ros2launch", "launch_ros",
            "rosidl_default_generators", "rosidl_default_runtime",
        ])
    for package in packages:
        directory = prefix / "share" / package
        directory.mkdir(parents=True)
        (directory / "package.xml").touch()
    return prefix


def test_humble_check_requires_system_python_headers(host, monkeypatch, capsys):
    fake_ros_prefix(host, "humble")
    include = host / "python3.10-include"
    include.mkdir()
    real_run = subprocess.run

    def run_probe(command, **kwargs):
        assert command[0] == Path("/usr/bin/python3")
        setup = (
            "import sys, sysconfig, types\n"
            "sys.version_info = (3, 10, 0)\n"
            f"sysconfig.get_path = lambda name: {str(include)!r}\n"
            "for module in ('colcon_core', 'colcon_ros', 'ensurepip'):\n"
            "    sys.modules[module] = types.ModuleType(module)\n"
        )
        return real_run([sys.executable, "-I", "-B", "-c", setup + command[-1]], **kwargs)

    monkeypatch.setattr(install_ros2.subprocess, "run", run_probe)
    command = ["install", "--check", "--robot", "fr5", "--ros2", "humble"]
    assert standalone.main(command) == 1
    assert "python3-dev" in capsys.readouterr().err
    (include / "Python.h").touch()
    assert standalone.main(command) == 0


def test_interrupted_install_can_retry_but_rejects_another_configuration(host, monkeypatch, capsys):
    for distro in ("humble", "jazzy"):
        fake_ros_prefix(host, distro, dobot=True)
    monkeypatch.setattr(install_ros2.subprocess, "run", Mock(return_value=Mock(returncode=0)))
    work = host / "shared work"
    monkeypatch.setenv("HAKONIWA_WORK_DIR", str(work))
    command = ["install", "--inherit-env", "--robot", "nova5", "--ros2", "humble"]
    assert standalone.main([*command, "--check"]) == 0
    assert not work.exists()

    marker = work / "ros-install.json"
    identity = {"robot": "nova5", "ros2": "humble"}
    leftover = work / "dobot-ros/build/CMakeCache.txt"
    attempts = []

    def prepare_sources(inst):
        assert json.loads(marker.read_text()) == identity
        assert not inst.report.exists()
        attempts.append((inst.args.robot, inst.args.ros2))

    def install(inst):
        if len(attempts) == 1:
            leftover.parent.mkdir(parents=True)
            leftover.write_text("partial Humble build")
            raise RuntimeError("interrupted during Dobot colcon")
        assert leftover.read_text() == "partial Humble build"

    monkeypatch.setattr(standalone.Installer, "prepare_sources", prepare_sources)
    monkeypatch.setattr(standalone.Installer, "install", install)
    monkeypatch.setattr(standalone.Installer, "activate", lambda self, target: None)
    assert standalone.main(command) == 1
    assert "interrupted during Dobot colcon" in capsys.readouterr().err
    assert not (work / "ros2/ros-workspace.json").exists()
    assert not (work / "standalone-versions.json").exists()
    assert standalone.main(command) == 0
    assert attempts == [("nova5", "humble"), ("nova5", "humble")]

    monkeypatch.setenv("HAKONIWA_ROS2_WS", str(host / "different ros workspace"))
    for other, message in (
        (["--robot", "nova5", "--ros2", "jazzy"], "expected jazzy, got humble"),
        (["--robot", "fr5", "--ros2", "humble"], "expected fr5, got nova5"),
        (["--robot", "nova5"], "Select a standalone HAKONIWA_WORK_DIR"),
    ):
        assert standalone.main(["install", "--inherit-env", *other]) == 1
        assert message in capsys.readouterr().err
    assert attempts == [("nova5", "humble"), ("nova5", "humble")]
    assert json.loads(marker.read_text()) == identity
    assert leftover.read_text() == "partial Humble build"


def test_check_preserves_legacy_work_with_a_matching_identity(host, monkeypatch, capsys):
    fake_ros_prefix(host, "humble", dobot=True)
    monkeypatch.setattr(install_ros2.subprocess, "run", Mock(return_value=Mock(returncode=0)))
    inst = installer("nova5", "humble")
    (inst.work / "dobot-ros").mkdir(parents=True)
    args = ["install", "--robot", "nova5", "--ros2", "humble", "--check"]
    assert standalone.main(args) == 1
    assert "Unidentified build files" in capsys.readouterr().err
    assert not inst.ros_work_identity.exists()

    ws = inst.ros.workspace
    ws.mkdir()
    identity = install_ros2.ros2_workspace.check_workspace(ws, "humble", inst.ros.recipe)
    (ws / "ros-workspace.json").write_text(json.dumps({"identity": identity, "status": "building"}))
    assert standalone.main(args) == 0
    assert not inst.ros_work_identity.exists()


@pytest.mark.parametrize("key", ["ROS_DISTRO", "VIRTUAL_ENV", "HAKONIWA_WORKSPACE_ACTIVE"])
def test_mixed_shell_fails_before_checkout(host, monkeypatch, key, capsys):
    monkeypatch.setenv(key, "1")
    assert standalone.main(["install", "--ros2", "jazzy"]) == 1
    assert "fresh shell" in capsys.readouterr().err
    assert not list(host.iterdir())


@pytest.mark.parametrize("robot", standalone.ROBOTS)
@pytest.mark.parametrize(("distro", "base"), [("humble", "work-ros2-humble"), ("jazzy", "work-ros2")])
def test_separate_profiles_and_pinned_sources(host, robot, monkeypatch, distro, base):
    inst = installer(robot, distro)
    assert inst.work == host / base / robot
    assert inst.ros.workspace == inst.work / "ros2"
    assert inst.env["HAKONIWA_ROS2_TCP_HOST"] == inst.env["HAKONIWA_ROS2_TCP_BIND"] == "127.0.0.1"
    assert inst.env["HAKONIWA_ROS2_WS"] == str(inst.ros.workspace)
    assert inst.env["HAKONIWA_WORK_DIR"] == str(inst.work)
    pins = json.loads((TOOLS / "dobot/versions.json").read_text())
    assert "hakoniwa-robot-runtime" not in pins
    assert "hakoniwa-pdu-endpoint" not in pins
    foundation = json.loads((TOOLS.parent / "versions/standalone.json").read_text())["foundation"]
    pins["hakoniwa-pdu-endpoint"] = foundation["hakoniwa-pdu-endpoint"]
    names = {"hakoniwa-pdu-endpoint", "hakoniwa-pdu-ros"}
    if robot == "nova5":
        names.update({"DOBOT_6Axis_ROS2_V4", "hakoniwa-pdu-rpc", "hakoniwa-pdu-registry"})
    checkout = Mock()
    monkeypatch.setattr(inst, "checkout", checkout)
    inst.ros.prepare_sources()
    assert {call.args[0] for call in checkout.call_args_list} == {"ros2/" + n for n in names}
    for call in checkout.call_args_list:
        name, path, url, revision = call.args
        assert path == inst.work / "sources" / robot / name
        assert url.endswith("/" + path.name + ".git")
        assert revision == pins[path.name]
        inst.validate_pin(name, revision)


@pytest.mark.parametrize("robot", standalone.ROBOTS)
@pytest.mark.parametrize("distro", ["humble", "jazzy"])
def test_build_uses_separate_shells_and_only_virtual_packages(host, robot, monkeypatch, distro):
    work = host / "custom work"
    ws = host / "custom ros"
    monkeypatch.setenv("HAKONIWA_WORK_DIR", str(work))
    monkeypatch.setenv("HAKONIWA_ROS2_WS", str(ws))
    inst = standalone.Installer(standalone.arguments(
        ["install", "--inherit-env", "--robot", robot, "--ros2", distro, "--headless"]
    ))
    assert inst.work == work and inst.ros.workspace == ws
    commands = []

    def record(*args, **kwargs):
        commands.append(list(map(str, args)))
        if args[0] == "bash":
            assert kwargs["cwd"] == work
            assert str(inst.python) not in args[2]

    monkeypatch.setattr(inst, "run", record)
    monkeypatch.setattr(inst, "record_versions", Mock())
    monkeypatch.setattr(install_ros2.os, "access", lambda path, mode: True)
    inst.install()
    (configure,) = [c for c in commands if "--ros2-tcp" in c]
    assert "--headless" in configure and str(inst.python) in configure
    (build,) = [c for c in commands if str(standalone.ROOT / "tools/recipe/ros2_workspace.py") in c]
    assert build[4] == "/usr/bin/python3" and str(ws) in build
    assert str(host / distro / "setup.bash") in build[2]
    assert build[build.index("--ros-distro") + 1] == distro
    assert str(inst.ros.recipe) in build
    assert "--ros2-tcp" not in commands[-1] and commands[-1][-1] == "doctor"
    if robot != "nova5":
        assert "--with-rpc" not in build
        assert not any(
            "--packages-select" in c or "-DHAKO_ARM_ENABLE_DOBOT=ON" in c for c in commands
        )
        return
    assert "--with-rpc" in build
    assert [
        c[c.index("--packages-select") + 1 : c.index("--cmake-args")]
        for c in commands if "--packages-select" in c
    ] == [["dobot_msgs_v4", "dobot_demo"], ["hakoniwa_dobot", "hakoniwa_arm_samples"]]
    assert all(
        set(c[c.index("--cmake-args") + 1 :]) == {
            "-DPython3_EXECUTABLE=/usr/bin/python3",
            "-DPYTHON_EXECUTABLE=/usr/bin/python3",
        }
        for c in commands if "--cmake-args" in c
    )
    assert "dobot_bringup" not in str(commands)
    assert any("-DHAKO_ARM_ENABLE_DOBOT=ON" in c for c in commands)
    assert "robot-arm-dobot-asset" in commands[-3]
    assert str(standalone.ROOT / "tools/dobot/adapt_launcher.py") in commands[-2]


def test_standalone_smoke_rejects_workdir_switched_to_ros(host):
    inst = standalone.Installer(standalone.arguments(["test", "--smoke"]))
    inst.work.mkdir(parents=True)
    inst.model = {}
    inst.report.write_text(json.dumps({"model_source": {}, "ros2": "jazzy"}))
    with pytest.raises(RuntimeError, match="standalone HAKONIWA_WORK_DIR"):
        inst.check_previous_install()


def test_jazzy_smoke_rejects_standalone_or_old_ros_sources(host):
    inst = standalone.Installer(standalone.arguments(["test", "--ros2", "jazzy", "--smoke"]))
    assert inst.work == host / "work-ros2/nova5"
    inst.work.mkdir(parents=True)
    inst.model = {}
    report = {"robot": "nova5", "model_source": {}, "repositories": {}}
    inst.report.write_text(json.dumps(report))
    with pytest.raises(RuntimeError, match="ROS 2"):
        inst.check_previous_install()
    report["ros2"] = "jazzy"
    inst.report.write_text(json.dumps(report))
    inst.sources["ros2/hakoniwa-pdu-ros"] = (host, "url", "pin")
    with pytest.raises(RuntimeError, match="ros2/hakoniwa-pdu-ros"):
        inst.check_previous_install()


@pytest.mark.parametrize("distro", ["humble", "jazzy"])
def test_ros_generation_validation_retry_and_downgrade(host, monkeypatch, distro):
    root = standalone.ROOT
    pins = {"foundation": {}, "recipe": {}, standalone.COMPOSER: "pack",
            "runtime": {"revision": "native"}}
    (root / "versions").mkdir(parents=True)
    (root / "versions/standalone.json").write_text(json.dumps(pins))
    model = {"repo": "url", "revision": "model"}
    monkeypatch.setattr(standalone.Installer, "load_yaml", lambda *a: [model])
    monkeypatch.setattr("recipe.ros2_smoke.validate_install", lambda *a, **kw: None)
    active = installer("nova5", distro)
    sources = install_ros2.ros2_workspace.SOURCES
    name = "hakoniwa-pdu-ros"
    original = sources[name]

    def complete(inst):
        inst.ros.reserve_work_dir()
        revisions = {standalone.COMPOSER: "pack", standalone.RUNTIME: "native"}
        revisions.update({f"ros2/{k}": v for k, v in inst.ros.revisions().items()})
        inst.report.write_text(json.dumps({
            "robot": "nova5", "ros2": distro, "model_source": {"url": "url", "revision": "model"},
            "repositories": {k: {"revision": v} for k, v in revisions.items()},
        }))
        profiles = inst.work / "profiles"
        profiles.mkdir(exist_ok=True)
        for role in ("bridge", "control", "monitor"):
            (profiles / f"activate-host-ros-{role}.bash").write_text(str(inst.work))

    complete(active)
    assert active.update_target() is active
    active.activate(active)
    monkeypatch.setitem(sources, name, "new")
    active.session.parent.mkdir(parents=True)
    active.session.touch()
    monkeypatch.setattr(active, "session_command", lambda *a, **kw: '{"state":"RUNNING"}')
    with pytest.raises(RuntimeError, match="Stop"):
        active.update_target()
    active.session.unlink()
    monkeypatch.setenv("HAKONIWA_ROS2_WS", str(host / "external"))
    external = standalone.Installer(standalone.arguments(
        ["install", "--ros2", distro, "--inherit-env", "--update"]
    ))
    with pytest.raises(ValueError, match="External workspace preserved"):
        external.update_target()
    assert not (host / "external").exists()
    target = active.update_target()
    assert target.work.parent == active.base / "generations"
    assert target.ros.workspace == target.work / "ros2"
    complete(target)
    with monkeypatch.context() as patch:
        patch.setattr("recipe.ros2_smoke.validate_install", Mock(side_effect=ValueError("incomplete")))
        with pytest.raises(ValueError, match="incomplete"):
            active.activate(target)
    assert installer("nova5", distro).work == active.work
    assert active.update_target().work == target.work
    active.activate(target)
    assert (active.pointer / "activate-host-ros-bridge.bash").read_text() == str(target.work)
    for command in (["install"], ["run", "start"], ["test", "--smoke"]):
        selected = standalone.Installer(standalone.arguments([*command, "--ros2", distro]))
        assert selected.work == target.work and selected.ros.workspace == target.ros.workspace
    monkeypatch.setitem(sources, name, original)
    downgrade = installer("nova5", distro).update_target()
    assert downgrade.work != target.work
    complete(downgrade)
    target.activate(downgrade)
    assert installer("nova5", distro).work == downgrade.work
    assert target.report.is_file() and active.report.is_file()
