import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/lib"))
from hakoniwa_robot_arm.controllers.gamepad import normalize, validate_device
from hakoniwa_robot_arm.controllers.manual_jog import ManualJogController


@pytest.mark.parametrize("os_name,profile", [("Darwin", "macos"), ("Linux", "ubuntu")])
@pytest.mark.parametrize("robot,names", [
    ("nova5", [f"joint{i}" for i in range(1, 7)]),
    ("fr5", [f"j{i}_joint" for i in range(1, 7)]),
    ("so101", ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]),
])
def test_dualsense_bindings(os_name, profile, robot, names):
    device = json.loads((ROOT / f"profiles/gamepads/dualsense/{profile}-pygame.json").read_text())
    mapping = json.loads((ROOT / f"recipes/{robot}/config/controller/manual.json").read_text())
    validate_device(device, os_name=os_name, backend="pygame", device_name="DualSense",
                    axis_count=4, button_count=11)
    limits = dict.fromkeys(names, (-1, 1))
    initial = dict.fromkeys(names, 0)
    axes = [2, 3, 3, 2, 1, 0] if robot != "so101" else [2, 3, 3, 2, 0, 1]
    for joint, axis, bank in zip(names, axes, [None, None, 10, 10, 3, 3]):
        def raw(value, enabled=True):
            joystick = SimpleNamespace(
                get_axis=lambda i: value if i == axis else 0,
                get_button=lambda i: i == bank or (enabled and i == 9),
            )
            return normalize(joystick, device)

        jog = ManualJogController(mapping, limits)
        assert not any(jog.update(raw(0.05), initial, 1).positions)
        target = jog.update(raw(1), initial, 10)
        expected = {**initial, joint: -1 if axis in (1, 3) else 1}
        assert dict(zip(target.joint_names, target.positions)) == expected
        assert jog.update(raw(1, False), initial, 1) is None
        assert not any(jog.update(raw(0), initial, 1).positions)


def test_gamepad_uses_separate_workspace_and_rejects_demo(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "tools"))
    import standalone

    monkeypatch.setattr(standalone, "ROOT", tmp_path / "arm")
    monkeypatch.setattr(standalone.platform, "system", lambda: "Linux")
    monkeypatch.setattr(standalone.platform, "release", lambda: "native")
    inst = standalone.Installer(standalone.arguments(["run", "--gamepad", "start"]))
    assert inst.work == tmp_path / "work-gamepad/nova5"
    with pytest.raises(RuntimeError, match="mode mismatch"):
        inst.check_identity({"robot": "nova5"})
    launcher = inst.session.parents[1] / "config/launcher.json"
    launcher.parent.mkdir(parents=True)
    launcher.write_text(json.dumps({"assets": [{"name": "nova5-trajectory-sender"}]}))
    with pytest.raises(RuntimeError, match="Unexpected launcher"):
        inst.validate_launcher()
    monkeypatch.setattr(standalone.platform, "release", lambda: "Microsoft-WSL2")
    with pytest.raises(SystemExit):
        standalone.arguments(["install", "--gamepad"])
