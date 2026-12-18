"""Check the host ROS installer plan without ROS or network access."""

import json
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
    prefix = host / distro
    prefix.mkdir()
    (prefix / "setup.bash").touch()
    for package in (
        "rclpy",
        "ros2cli",
        "ros2pkg",
        "ros2run",
        "sensor_msgs",
        "trajectory_msgs",
        "geometry_msgs",
        "std_msgs",
    ):
        directory = prefix / "share" / package
        directory.mkdir(parents=True)
        (directory / "package.xml").touch()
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
    other = "humble" if distro == "jazzy" else "jazzy"
    inst.report.write_text(json.dumps({"robot": "fr5", "ros2": other}))
    with pytest.raises(RuntimeError, match="ROS 2"):
        inst.ros.check_host()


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
    inst = installer(robot, distro)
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
