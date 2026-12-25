"""Print the wrist force-torque sensor's WrenchStamped output from shared memory."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path


def wrench_channel(manifest, manifest_dir):
    """(PDU robot, PDU name) of the manifest's WrenchStamped output."""
    for component in manifest["components"]:
        if component["type"] != "sensor_output":
            continue
        output = json.loads((manifest_dir / component["config"]).read_text())["pdu_config"]
        if output["message_type"] == "geometry_msgs/WrenchStamped":
            return component.get("pdu_robot", manifest["name"]), output["pdu_name"]
    raise ValueError("the manifest has no WrenchStamped output; configure with --sensors")


def read(manifest_path, duration):
    import hakopy
    from hakoniwa_pdu.impl.shm_communication_service import ShmCommunicationService
    from hakoniwa_pdu.pdu_manager import PduManager
    from hakoniwa_pdu.pdu_msgs.geometry_msgs.pdu_conv_WrenchStamped import pdu_to_py_WrenchStamped

    manifest = json.loads(manifest_path.read_text())
    robot, channel = wrench_channel(manifest, manifest_path.parent)
    manager = PduManager()
    manager.initialize(
        config_path=str(manifest_path.parent / manifest["pdu_def"]),
        comm_service=ShmCommunicationService(),
    )
    manager.start_service_nowait()
    try:
        if not hakopy.init_for_external():
            raise RuntimeError("cannot connect to the simulated arm")
        deadline = time.monotonic() + duration
        last = None
        while time.monotonic() < deadline:
            # SHM reads only return the last buffer. Refresh it on every poll.
            if not manager.run_nowait():
                raise RuntimeError("cannot refresh shared-memory channels")
            raw = manager.read_pdu_raw_data(robot, channel)
            if raw is not None and any(raw):  # zero-filled before the first publication
                sample = pdu_to_py_WrenchStamped(raw)
                stamp = sample.header.stamp.sec + sample.header.stamp.nanosec * 1e-9
                if stamp != last:
                    last = stamp
                    f, t = sample.wrench.force, sample.wrench.torque
                    print(f"t={stamp:8.3f} s  force=({f.x:+8.3f}, {f.y:+8.3f}, {f.z:+8.3f}) N"
                          f"  |force|={math.hypot(f.x, f.y, f.z):7.3f} N"
                          f"  torque=({t.x:+7.3f}, {t.y:+7.3f}, {t.z:+7.3f}) N m", flush=True)
            time.sleep(0.5)
        if last is None:
            raise RuntimeError(f"{robot}/{channel}: no samples received")
    finally:
        manager.stop_service_nowait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="generated asset manifest with the sensors")
    parser.add_argument("--duration", type=float, default=15.0, help="seconds to read (default 15)")
    options = parser.parse_args()
    try:
        read(options.manifest, options.duration)
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        sys.exit(f"[NG] {error}")
