"""Exercise the standalone motion check without a running simulator or Foundation."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/recipe"))
from common import arm
from tools.control import check_motion as motion


def demo(robot):
    return json.loads((ROOT / "recipes" / robot / "demo-trajectory.json").read_text())


@pytest.mark.parametrize("robot", ["nova5", "fr5", "so101", "excavator", "iiwa14"])
def test_return_to_start_demo_requires_all_intermediate_excursions(robot):
    trajectory = demo(robot)
    check = motion.MotionCheck(trajectory)
    points = trajectory["points"]
    assert points[0]["positions"] == points[-1]["positions"]
    assert len(check.targets) == {"excavator": 4, "iiwa14": 7}.get(robot, 6)
    for point in (points[0], points[-1]):
        assert not check.observe(check.names, point["positions"])
    for point in points:
        # JointState values must be mapped by name even when reordered.
        check.observe(check.names[::-1], point["positions"][::-1])
    assert not check.pending


@pytest.mark.parametrize("name", ["asset-manifest.json", "asset-manifest-environment.json"])
def test_motion_probe_uses_configured_manifest(tmp_path, monkeypatch, name):
    monkeypatch.setattr(arm, "ROBOT_ID", "nova5")
    monkeypatch.setattr(arm, "foundation_python", lambda *_: sys.executable)
    workspace = SimpleNamespace(recipe_config=tmp_path, recipe_root=tmp_path)
    manifest = str(tmp_path / name)
    trajectory = str(ROOT / "recipes/nova5/demo-trajectory.json")
    plant = {
        "name": "nova5-plant",
        "command": str(arm.binary(workspace)),
        "args": ["--manifest", manifest, "--no-viewer", "--realtime-sync-cycle-msec", "50"],
    }
    sender = {"name": "nova5-trajectory-sender", "args": ["send", manifest, "--trajectory", trajectory]}
    launcher = tmp_path / "launcher.json"
    launcher.write_text(json.dumps({"assets": [plant, sender]}))
    assert arm.motion_probe(None, workspace)[-2:] == [manifest, trajectory]

    plant["args"][1] = str(tmp_path.parent / name)
    sender["args"][1] = plant["args"][1]
    launcher.write_text(json.dumps({"assets": [plant, sender]}))
    with pytest.raises(arm.RecipeError, match="headless demo"):
        arm.motion_probe(None, workspace)


def test_stationary_gripper_is_a_failure_even_if_arm_moves():
    trajectory = demo("so101")
    check = motion.MotionCheck(trajectory)
    for point in trajectory["points"]:
        point["positions"][check.names.index("gripper")] = 0.0
        assert not check.observe(check.names, point["positions"])
    assert check.pending == {"gripper"}
    with pytest.raises(ValueError, match="stationary.*gripper"):
        motion.MotionCheck(trajectory)


def test_check_needs_direction_and_range():
    check = motion.MotionCheck(
        {
            "joint_names": ["j"],
            "points": [
                {"time_from_start": 0, "positions": [1]},
                {"time_from_start": 1, "positions": [-1]},
            ],
        }
    )
    assert not check.observe(["j"], [0.6])  # already at 20%, no other sample
    assert not check.observe(["j"], [0.59])  # jitter is below 10% of excursion
    assert check.observe(["j"], [0.35])
    reverse = motion.MotionCheck(demo("fr5"))
    assert not reverse.observe(reverse.names, [0] * 6)
    assert not reverse.observe(reverse.names, [-d for _, d in reverse.targets.values()])
    assert reverse.pending == set(reverse.names)


def test_bad_joint_state():
    check = motion.MotionCheck(demo("nova5"))
    for names in (demo("fr5")["joint_names"], check.names[:5], ["joint1"] * 6):
        with pytest.raises(ValueError, match="names"):
            check.observe(names, [0] * 6)
    for value in (float("inf"), float("nan")):
        with pytest.raises(ValueError, match="non-finite"):
            check.observe(check.names, [value] + [0] * 5)


@pytest.mark.parametrize(
    "raw, reason", [(b"\x00", "no JointState"), (b"sample", "no expected motion")]
)
def test_timeout_without_data_or_motion(monkeypatch, raw, reason):
    check = motion.MotionCheck(demo("fr5"))
    manager = Mock()
    manager.read_pdu_raw_data.return_value = raw
    monkeypatch.setattr(motion.time, "monotonic", Mock(side_effect=[0, 0, 1, check.timeout]))
    monkeypatch.setattr(motion.time, "sleep", lambda _: None)
    decode = Mock(return_value=SimpleNamespace(name=check.names, position=[0] * 6))
    with pytest.raises(RuntimeError, match=reason):
        motion.wait_for_motion(manager, "FR5", "state", decode, check)
    assert manager.run_nowait.call_count == 2
    assert decode.call_count == (2 if any(raw) else 0)


@pytest.fixture
def session(tmp_path, monkeypatch):
    workspace = SimpleNamespace(recipe_logs=tmp_path, recipe_root=tmp_path)
    monkeypatch.setattr(arm, "ROBOT_ID", "fr5")
    monkeypatch.setattr(arm, "workspace_and_foundation", lambda: (None, workspace))
    monkeypatch.setattr(arm, "environment", lambda *_: {})
    monkeypatch.setattr(arm, "motion_probe", lambda *_: ["observe"])
    monkeypatch.setattr(arm, "launcher_command", lambda f, w, operation: [operation])
    monkeypatch.setattr(arm, "launch", Mock(return_value=0))
    monkeypatch.setattr(arm, "wait_for_demo", Mock(return_value=0))
    monkeypatch.setattr(arm.time, "sleep", lambda _: None)
    monkeypatch.setattr(arm, "run", Mock(return_value=0))
    monkeypatch.setattr(arm, "state", Mock(side_effect=["RUNNING", "TERMINATED"]))
    (tmp_path / "fr5-plant.out").write_text("ready")
    (tmp_path / "fr5-trajectory-sender.out").write_text("Successfully sent")
    (tmp_path / "launcher.json").write_text('{"assets":[]}')
    workspace.recipe_config = tmp_path
    return workspace


def test_terminate_only_our_session(session):
    arm.launch.return_value = 2  # Launcher rejects a session already in use.
    assert arm.smoke(True) == 1
    arm.run.assert_not_called()
    arm.launch.return_value = 0
    assert arm.smoke(True) == 0
    assert [call.args[0] for call in arm.run.call_args_list] == [["observe"], ["terminate"]]


@pytest.mark.parametrize("unready", [True, False])
def test_terminate_on_failed_startup_or_observation(session, unready):
    arm.wait_for_demo.return_value = int(unready)
    arm.run.side_effect = lambda cmd, **kwargs: int(cmd == ["observe"])
    arm.state.side_effect = ["TERMINATED"]
    assert arm.smoke(True) == 1
    assert arm.run.call_args.args[0] == ["terminate"]


@pytest.mark.parametrize("code, state", [(0, "RUNNING"), (1, "TERMINATED")])
def test_cleanup_failure_is_fatal(session, code, state):
    arm.run.side_effect = [0, code]
    arm.state.side_effect = ["RUNNING"] + [state] * 20
    with pytest.raises(arm.RecipeError, match="terminate"):
        arm.smoke(True)


def test_excavator_requires_drive_then_sustained_stop():
    driven = "base_velocity=[0.5, 0, 0] ctrl=[1, 1, 1, 1, 1, 1]\n"
    stopped = "base_velocity=[0, 0, 0] ctrl=[0, 0, 0, 0, 0, 0]\n"
    assert arm.excavator_drive_stopped(driven + stopped * 2)
    assert not arm.excavator_drive_stopped(stopped * 2)
    assert not arm.excavator_drive_stopped(driven + stopped)
    assert not arm.excavator_drive_stopped(driven + stopped * 2 + driven)
    assert not arm.excavator_drive_stopped(driven + stopped.replace("[0,", "[0.2,", 1) * 2)


def test_excavator_waits_for_two_new_samples_after_transient(monkeypatch):
    drive = "base_velocity=[0.4, 0, 0] ctrl=[1, 1, 1, 1, 1, 1]\n"
    still = "base_velocity=[0.001, 0, 0] ctrl=[0, 0, 0, 0, 0, 0]\n"
    transient = drive + still * 3 + still.replace("0.001", "-0.051")
    log = Mock()
    log.read_text.side_effect = [transient, transient + still, transient + still * 2]
    monkeypatch.setattr(arm.time, "sleep", lambda _: None)
    assert arm.wait_for_excavator_stop(log) == transient + still * 2


def test_excavator_timeout_reports_last_samples():
    log = Mock()
    log.read_text.return_value = "base_velocity=[0.4, 0, 0] ctrl=[1, 1, 1, 1, 1, 1]\n"
    with pytest.raises(arm.RecipeError, match="Last samples: .*0.4"):
        arm.wait_for_excavator_stop(log, timeout=0)


def test_sensor_values_and_size():
    from tools.control import read_wrench as sensors

    force = SimpleNamespace(x=3.0, y=4.0, z=0.0)
    torque = SimpleNamespace(x=0.0, y=0.0, z=0.0)
    message = SimpleNamespace(wrench=SimpleNamespace(force=force, torque=torque))
    assert sensors.checked_force(message) == 5
    torque.y = float("inf")
    with pytest.raises(ValueError, match="non-finite"):
        sensors.checked_force(message)
    cloud = SimpleNamespace(width=4, height=2, point_step=4, row_step=16, data=bytes(32))
    assert sensors.check_cloud(cloud, 8) == 8
    with pytest.raises(ValueError, match="LiDAR"):
        sensors.check_cloud(cloud, 9)
    cloud.data = bytes(31)
    with pytest.raises(ValueError, match="LiDAR"):
        sensors.check_cloud(cloud, 8)


def test_sensor_requires_new_publications(monkeypatch):
    from tools.control import read_wrench as sensors

    manager = Mock()
    manager.read_pdu_raw_data.side_effect = [bytes(3), b'1', b'1', b'2']
    monkeypatch.setattr(sensors.time, "sleep", lambda _: None)
    monkeypatch.setattr(sensors, "sample_time", float)
    channel = ("robot", "wrist")
    assert sensors.check_stream(manager, channel, int, int) == [(1, 1), (2, 2)]
    with pytest.raises(RuntimeError, match="advancing samples"):
        sensors.check_stream(manager, channel, int, int, timeout=0)


def test_iiwa_tool_weight_and_settling(monkeypatch):
    from tools.control import read_wrench as sensors

    manager = Mock()
    manager.read_pdu_raw_data.side_effect = [b'1', b'2', b'11', b'12', b'13']
    monkeypatch.setattr(sensors.time, "sleep", lambda _: None)
    monkeypatch.setattr(sensors, "sample_time", float)
    samples = sensors.check_stream(manager, ("IIWA14", "wrist"), int, lambda _: 9.146, count=3, settle=10)
    assert [stamp for stamp, _ in samples] == [11, 12, 13]
    sensors.check_tool_weight(samples, 0.9323)
    with pytest.raises(ValueError, match="wrist force"):
        sensors.check_tool_weight(samples, 0.9323 + 0.255)
