"""Print the wrist force-torque sensor's WrenchStamped output from shared memory."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path


def sensor_channel(manifest, manifest_dir, message_type):
    """(PDU robot, PDU name) of the requested sensor output."""
    for component in manifest["components"]:
        if component["type"] != "sensor_output":
            continue
        output = json.loads((manifest_dir / component["config"]).read_text())["pdu_config"]
        if output["message_type"] == message_type:
            return component.get("pdu_robot", manifest["name"]), output["pdu_name"]
    raise ValueError(f"the manifest has no {message_type} output. Configure with --sensors")


def wrench_channel(manifest, manifest_dir):
    return sensor_channel(manifest, manifest_dir, "geometry_msgs/WrenchStamped")


def sample_time(sample):
    return sample.header.stamp.sec + sample.header.stamp.nanosec * 1e-9


def checked_force(sample):
    f, t = sample.wrench.force, sample.wrench.torque
    if not all(math.isfinite(value) for value in (f.x, f.y, f.z, t.x, t.y, t.z)):
        raise ValueError("non-finite wrist force or torque")
    return math.hypot(f.x, f.y, f.z)


def check_cloud(cloud, points):
    if (points <= 0 or cloud.width * cloud.height != points or cloud.point_step <= 0
            or cloud.row_step < cloud.point_step * cloud.width
            or len(cloud.data) != cloud.row_step * cloud.height):
        raise ValueError(f"expected {points} LiDAR points, got {cloud.width} x {cloud.height}, "
                         f"{len(cloud.data)} bytes")
    # A ray without a return legitimately contains infinity.
    return points


def check_stream(manager, channel, decode, validate, count=2, timeout=5, settle=0):
    robot, name = channel
    samples = []
    first_stamp = None
    deadline = time.monotonic() + timeout + settle
    while time.monotonic() < deadline:
        if not manager.run_nowait():
            raise RuntimeError("cannot refresh shared-memory channels")
        raw = manager.read_pdu_raw_data(robot, name)
        if raw is not None and any(raw):
            sample = decode(raw)
            stamp = sample_time(sample)
            if first_stamp is None and stamp > 0:
                first_stamp = stamp
            if first_stamp is not None and stamp >= first_stamp + settle and (not samples or stamp > samples[-1][0]):
                samples.append((stamp, validate(sample)))
                if len(samples) == count:
                    print(f"[OK] {robot}/{name} (time, value): {samples}")
                    return samples
        time.sleep(0.05)
    raise RuntimeError(f"{robot}/{name}: expected {count} advancing samples before timeout, got {samples}")


def check_tool_weight(samples, mass):
    expected = mass * 9.81
    if not math.isfinite(expected) or expected <= 0:
        raise ValueError("invalid tool mass")
    for stamp, force in samples:
        if not math.isclose(force, expected, rel_tol=0.0, abs_tol=0.05):
            raise ValueError(f"wrist force at {stamp:.3f} s: {force:.3f} N, expected {expected:.3f} ± 0.05 N")
    print(f"[OK] stationary tool ({mass} kg): {expected:.3f} ± 0.05 N")


def verify_sensors(manager, manifest, directory, trajectory_path):
    from hakoniwa_pdu.pdu_msgs.geometry_msgs.pdu_conv_WrenchStamped import pdu_to_py_WrenchStamped
    from hakoniwa_pdu.pdu_msgs.sensor_msgs.pdu_conv_PointCloud2 import pdu_to_py_PointCloud2

    instances = next(c for c in manifest["components"] if c["type"] == "sensor_instances")
    path = directory / instances["config"]
    sensors = json.loads(path.read_text())["sensors"]
    if any(sensor["implementation"] != "reference" for sensor in sensors):
        raise ValueError("standalone smoke requires reference sensors")
    wrist = wrench_channel(manifest, directory)
    if manifest["name"] == "IIWA14":
        payload = json.loads((trajectory_path.parent / "config/model/wrist-payload.json").read_text())
        duration = json.loads(trajectory_path.read_text())["points"][-1]["time_from_start"]
        # Motion has already been observed. Waiting one full trajectory from the
        # first wrench sample also covers a late start of the trajectory sender.
        samples = check_stream(manager, wrist, pdu_to_py_WrenchStamped, checked_force,
                               count=3, settle=duration + 1.0)
        check_tool_weight(samples, payload["tool"]["mass_kg"])
        return
    check_stream(manager, wrist, pdu_to_py_WrenchStamped, checked_force)
    lidar = next(sensor for sensor in sensors if sensor["type"] == "lidar")
    scan = json.loads((path.parent / lidar["definition"]).read_text())["scan"]
    points = scan["horizontal"]["samples"] * scan["vertical"]["samples"]
    check_stream(manager, sensor_channel(manifest, directory, "sensor_msgs/PointCloud2"),
                 pdu_to_py_PointCloud2, lambda sample: check_cloud(sample, points))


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
                stamp = sample_time(sample)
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
