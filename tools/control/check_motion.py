"""Observe the standalone demo through its shared-memory JointState output."""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path


class MotionCheck:
    def __init__(self, trajectory):
        self.names = trajectory["joint_names"]
        points = trajectory["points"]
        if not points or not self.names or len(set(self.names)) != len(self.names):
            raise ValueError("invalid demo joint names or points")
        if any(len(p["positions"]) != len(self.names) for p in points):
            raise ValueError("demo position count does not match joint names")
        self.timeout = float(points[-1]["time_from_start"]) + 5
        # Each demo returns to its starting pose. Require a measurable fraction
        # of each commanded excursion, not just two different endpoint values.
        self.targets = {}
        for i, name in enumerate(self.names):
            positions = [point["positions"][i] for point in points]
            start = positions[0]
            peak = max(positions, key=lambda p: abs(p - start))
            if peak == start or not all(map(math.isfinite, positions)):
                raise ValueError(f"invalid or stationary demo trajectory for {name}")
            self.targets[name] = (start, peak - start)
        if not math.isfinite(self.timeout) or self.timeout <= 5:
            raise ValueError("invalid demo duration")
        self.minimum = {}
        self.maximum = {}
        self.pending = set(self.targets)

    def observe(self, names, positions):
        if (
            len(names) != len(positions)
            or len(names) != len(self.names)
            or set(names) != set(self.names)
        ):
            raise ValueError(f"JointState names do not match the demo: {names}")
        for name, value in zip(names, positions):
            if not math.isfinite(value):
                raise ValueError(f"non-finite JointState for {name}")
            if name not in self.pending:
                continue
            start, excursion = self.targets[name]
            fraction = (value - start) / excursion
            low = self.minimum[name] = min(self.minimum.get(name, fraction), fraction)
            high = self.maximum[name] = max(self.maximum.get(name, fraction), fraction)
            if high >= 0.2 and high - low >= 0.1:
                self.pending.remove(name)
        return not self.pending


def wait_for_motion(manager, robot, channel, decode, check):
    deadline = time.monotonic() + check.timeout
    while time.monotonic() < deadline:
        # SHM reads only return the last buffer. Refresh it on every poll.
        if not manager.run_nowait():
            raise RuntimeError("cannot refresh shared-memory channels")
        raw = manager.read_pdu_raw_data(robot, channel)
        if raw is not None and any(raw):  # zero-filled before the first publication
            sample = decode(raw)
            if check.observe(sample.name, sample.position):
                print(f"[OK] {robot} observed motion: {', '.join(check.targets)}")
                return
        time.sleep(0.02)
    if not check.minimum:
        raise RuntimeError(f"{robot}: no JointState samples before timeout")
    raise RuntimeError(f"{robot}: no expected motion before timeout: {sorted(check.pending)}")


def verify(manifest_path, trajectory_path):
    import hakopy
    from hakoniwa_pdu.impl.shm_communication_service import ShmCommunicationService
    from hakoniwa_pdu.pdu_manager import PduManager
    from hakoniwa_pdu.pdu_msgs.sensor_msgs.pdu_conv_JointState import pdu_to_py_JointState

    manifest = json.loads(manifest_path.read_text())
    state = next(c for c in manifest["components"] if c["type"] == "joint_state")
    config = json.loads((manifest_path.parent / state["config"]).read_text())
    robot = state.get("pdu_robot", manifest["name"])
    channel = config["pdu_config"]["pdu_name"]
    check = MotionCheck(json.loads(trajectory_path.read_text()))
    if check.names != [joint["name"] for joint in config["spec"]["joints"]]:
        raise ValueError(f"{robot}: JointState configuration differs from the demo")
    manager = PduManager()
    manager.initialize(
        config_path=str(manifest_path.parent / manifest["pdu_def"]),
        comm_service=ShmCommunicationService(),
    )
    manager.start_service_nowait()
    try:
        if not hakopy.init_for_external():
            raise RuntimeError("cannot connect to the simulated arm")
        wait_for_motion(manager, robot, channel, pdu_to_py_JointState, check)
        if manifest_path.name == "asset-manifest-sensors.json":
            from read_wrench import verify_sensors

            verify_sensors(manager, manifest, manifest_path.parent, trajectory_path)
    finally:
        manager.stop_service_nowait()


if __name__ == "__main__":
    try:
        verify(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f"[NG] {error}")
