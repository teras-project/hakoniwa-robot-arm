"""Headless DualSense replay, started only by the temporary smoke launcher."""

import math
import sys
import time
from pathlib import Path

import arm_manual as adapter
from hakoniwa_pdu.pdu_msgs.sensor_msgs.pdu_conv_JointState import pdu_to_py_JointState


class Stick:
    """Raw right-stick horizontal input and L1 on the supported DualSense layouts."""

    def __init__(self, direction):
        self.direction = direction

    def get_axis(self, index):
        return self.direction if index == 2 else 0.0

    def get_button(self, index):
        return index == 9 and self.direction != 0


def replay(manifest_path, profile, joint):
    pdu, robot, channel, rate, _, _, layout = adapter.resolve_contract(manifest_path)
    state = next(c for c in adapter.load_json(manifest_path)["components"] if c["type"] == "joint_state")
    config = adapter.load_json(manifest_path.parent / state["config"])
    manager = adapter.PduManager()
    manager.initialize(config_path=str(pdu), comm_service=adapter.ShmCommunicationService())
    manager.start_service_nowait()
    try:
        if not adapter.hakopy.init_for_external():
            raise RuntimeError("Cannot connect to simulator")
        previous = None
        for direction in (0, 1, 0, -1, 0):
            sample = None
            sent = 0
            for _ in range(int(rate * (1.5 if direction else 0.75))):
                if not manager.run_nowait():
                    raise RuntimeError("Cannot refresh JointState")
                raw = manager.read_pdu_raw_data(state["pdu_robot"], config["pdu_config"]["pdu_name"])
                if raw is not None and any(raw):
                    msg = pdu_to_py_JointState(raw)
                    if not all(map(math.isfinite, msg.position)):
                        raise RuntimeError("Non-finite JointState")
                    sample = msg.position[list(msg.name).index(joint)]
                normalized = adapter.normalize(Stick(direction), profile)
                if manager.flush_pdu_raw_data_nowait(robot, channel, adapter.joy_payload(normalized, layout)):
                    sent += 1
                time.sleep(1.0 / rate)
            if sent < rate / 2:
                raise RuntimeError("Too few Joy samples delivered")
            print(f"right_x={direction}, {joint}={sample}", flush=True)
            if sample is None or (direction and direction * (sample - previous) < 0.05):
                raise RuntimeError(f"Missing or incorrect movement of {joint}")
            previous = sample
    finally:
        manager.stop_service_nowait()


if __name__ == "__main__":
    manifest, profile_path, joint, result = sys.argv[1:]
    replay(Path(manifest), adapter.load_json(Path(profile_path)), joint)
    Path(result).touch()
    # Let the smoke test verify the live launcher and terminate all assets.
    time.sleep(45)
