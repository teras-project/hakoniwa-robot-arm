"""The offline suite must not rely on a Foundation or on sibling checkouts."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import standalone as cli


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "arm checkout"
    root.mkdir()
    monkeypatch.setattr(cli, "ROOT", root)
    for name in ("HAKONIWA_COMPOSER", "HAKONIWA_BUSINESS_PACK_ROOT", "HAKONIWA_ROBOT_RUNTIME_ROOT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HAKONIWA_WORK_DIR", str(tmp_path / "custom work"))
    monkeypatch.chdir(tmp_path)
    return root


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


def test_checks_are_offline_and_invalid_id_is_rejected(workspace, monkeypatch):
    monkeypatch.setattr(cli, "check_host", lambda: None)
    assert cli.main(["install", "--check"]) == 0
    with pytest.raises(SystemExit):
        cli.main(["install", "--robot", "../other"])
    assert list(workspace.parent.iterdir()) == [workspace]


def test_missing_prerequisite_is_actionable(workspace, monkeypatch, capsys):
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)
    assert cli.main(["install", "--check"]) == 1
    error = capsys.readouterr().err
    assert "apt install" in error and "ruby" in error
    assert not (workspace.parent / "hakoniwa-business-pack").exists()


@pytest.mark.parametrize("robot", cli.ROBOTS)
def test_install_stages_and_retry(workspace, robot, monkeypatch, capsys):
    monkeypatch.setattr(cli, "check_host", lambda: None)
    commands = []
    clones = []

    def run(self, *cmd, capture=False):
        if cmd[:2] == ("git", "clone"):
            clones.append(cmd)
            tools = cmd[-1] / "tools"
            tools.mkdir(parents=True)
            for script in ("workspace.py", "recipe.py"):
                (tools / script).touch()
        elif cmd[0] == "ruby":
            return json.dumps(
                {
                    "recipe_local_requirements": {
                        cli.RUNTIME: {
                            "source": {"revision": "main", "url": "https://example.invalid/runtime"}
                        }
                    }
                }
            )
        else:
            assert cmd[1:4] == (self.workspace, "run", "--")
            assert self.env["GIT_TERMINAL_PROMPT"] == "0"
            assert self.env["PIP_NO_INPUT"] == "1"
            assert self.work == workspace.parent / "custom work"
            commands.append(cmd[4:])
            if len(commands) == 7:
                raise subprocess.CalledProcessError(2, cmd)

    monkeypatch.setattr(cli.Installer, "run", run)
    args = ["install", "--robot", robot, "--headless", "--non-interactive"]
    assert cli.main(args) == 1
    assert "Forge model" in capsys.readouterr().err
    assert len(commands) == 7
    assert cli.main(args) == 0
    assert cli.main(args) == 0
    assert len(clones) == 1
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
    assert stages[2][1] == install.workspace
    assert stages[0][-1] == install.runtime
    assert stages[4][-1] == install.forge
    assert all(cmd[1] == install.cli for cmd in stages[6:])
    assert [cmd[2] for cmd in stages if "--headless" in cmd] == ["configure", "build"]


@pytest.mark.parametrize("pin", [True, False])
def test_runtime_switch_preserves_sibling_and_reuses_isolated_clone(workspace, monkeypatch, pin):
    # Use local repositories so this also exercises the real, atomic clone path.
    source = workspace.parent / "source"
    subprocess.run(["git", "init", "-q", "-b", "main", source], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            source,
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "fixture",
        ],
        check=True,
    )
    sibling = workspace.parent / cli.RUNTIME
    subprocess.run(["git", "clone", "-q", source, sibling], check=True)
    subprocess.run(["git", "-C", sibling, "switch", "-q", "-c", "development"], check=True)
    revision = "main"
    if pin:
        revision = subprocess.check_output(
            ["git", "-C", source, "rev-parse", "HEAD"], text=True
        ).strip()
        subprocess.run(
            [
                "git",
                "-C",
                sibling,
                "-c",
                "user.name=test",
                "-c",
                "user.email=test@example.org",
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                "local development",
            ],
            check=True,
        )
    (sibling / "local").write_text("keep")
    args = cli.arguments(["install", "--robot", "fr5"])
    installer = cli.Installer(args)
    exporter = installer.composer / "recipes/tools/export_recipe_json.rb"
    exporter.parent.mkdir(parents=True)
    recipe = {
        "recipe_local_requirements": {
            cli.RUNTIME: {"source": {"revision": revision, "url": str(source)}}
        }
    }
    exporter.write_text("puts '" + json.dumps(recipe) + "'")
    for _ in range(2):
        installer = cli.Installer(args)
        installer.prepare_runtime()
        path = Path(installer.env["HAKONIWA_ROBOT_RUNTIME_ROOT"])
        assert path.is_relative_to(installer.work)
        assert (path / ".git").is_dir()
        if pin:
            assert (
                subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()
                == revision
            )
    assert (sibling / "local").read_text() == "keep"
    assert (
        subprocess.check_output(
            ["git", "-C", sibling, "branch", "--show-current"], text=True
        ).strip()
        == "development"
    )
    monkeypatch.setenv("HAKONIWA_ROBOT_RUNTIME_ROOT", str(sibling))
    with pytest.raises(RuntimeError, match="HAKONIWA_ROBOT_RUNTIME_ROOT"):
        cli.Installer(args).prepare_runtime()


@pytest.mark.parametrize("robot", cli.ROBOTS)
def test_smoke_checks_installed_arm_before_starting(workspace, robot, monkeypatch, capsys):
    args = ["test", "--robot", robot, "--smoke"]
    installer = cli.Installer(cli.arguments(args))
    assert cli.main(args) == 1
    assert f"./install.sh --robot {robot}" in capsys.readouterr().err
    installer.python.parent.mkdir(parents=True)
    installer.python.touch()
    commands = []

    def run(self, *cmd, capture=False):
        assert cmd[1:6] == (self.workspace, "run", "--", installer.python, installer.cli)
        commands.append(cmd[6:])

    monkeypatch.setattr(cli.Installer, "run", run)
    assert cli.main(args) == 0
    assert commands == [("doctor",), ("smoke", "--verify-motion")]
