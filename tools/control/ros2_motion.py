"""ROS 2 side of the isolated headless integration test."""

from __future__ import annotations

from contextlib import ExitStack
import math
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def check_isolation():
    parent = os.environ.get("HAKO_PARENT_NETNS")
    localhost = (
        os.environ.get("ROS_LOCALHOST_ONLY") == "1"
        or os.environ.get("ROS_AUTOMATIC_DISCOVERY_RANGE") == "LOCALHOST"
    )
    if (
        not parent
        or parent == os.readlink("/proc/self/ns/net")
        or {name for _, name in socket.if_nameindex()} != {"lo"}
        or not localhost
    ):
        raise RuntimeError("No private loopback network. Refusing to send commands.")


def verify_graph(node, dobot):
    expected = ["arm_motion_probe", "hakoniwa_pdu_ros_bridge"]
    if dobot:
        expected.append("dobot_virtual_services")
    names = sorted(node.get_node_names_and_namespaces())
    if names != sorted((name, "/") for name in expected):
        raise RuntimeError(f"Unexpected nodes on the virtual ROS graph: {names}")


def wait_until(executor, ready, seconds, label):
    deadline = time.monotonic() + seconds
    while not ready():
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out waiting for {label}")
        executor.spin_once(timeout_sec=0.05)


def get_positions(sample, joints):
    if (
        len(sample.name) != len(joints)
        or set(sample.name) != set(joints)
        or len(sample.position) != len(joints)
        or not all(map(math.isfinite, sample.position))
    ):
        raise ValueError(
            f"Invalid JointState: expected {joints}, got {sample.name}, {sample.position}"
        )
    return dict(zip(sample.name, sample.position, strict=True))


def trajectory_test(executor, node, samples, joints, points):
    from check_motion import MotionCheck
    from rclpy.duration import Duration
    from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

    message = JointTrajectory(joint_names=joints)
    for point in points:
        message.points.append(
            JointTrajectoryPoint(
                positions=point["positions"],
                time_from_start=Duration(seconds=point["time_from_start"]).to_msg(),
            )
        )
    check = MotionCheck({"joint_names": joints, "points": points})
    publisher = node.create_publisher(JointTrajectory, "/joint_trajectory", 1)
    wait_until(
        executor, lambda: publisher.get_subscription_count() == 1, 10, "trajectory subscriber"
    )
    verify_graph(node, False)
    initial = samples[-1]
    samples.clear()
    check.observe(initial.name, initial.position)
    publisher.publish(message)
    print(f"Published {len(points)} points to /joint_trajectory")

    def moved():
        while samples:
            sample = samples.popleft()
            check.observe(sample.name, sample.position)
        return not check.pending

    try:
        wait_until(executor, moved, check.timeout, "motion on /joint_states")
    except TimeoutError as exc:
        raise RuntimeError(f"No expected motion for {sorted(check.pending)}") from exc
    print("[OK] observed motion on /joint_states: " + ", ".join(joints))


def dobot_server(work):
    from hakoniwa_pdu_ros.service_binding import load_service_binding
    from hakoniwa_pdu_ros.service_config_generator import generate_service_configs
    from hakoniwa_pdu_ros.service_server_node import HakoniwaRosServiceServerNode

    binding = work / "dobot-services/dobot-services.json"
    generated = generate_service_configs(
        binding, output_dir=Path("/run/rpc"), offset_dir=work / "dobot-types/pdu/offset"
    )
    return HakoniwaRosServiceServerNode(
        load_service_binding(binding),
        generated.client_config,
        generated.endpoint_config,
        os.environ["HAKO_PDU_RPC_LIBRARY"],
        generated.services,
    )


def dobot_test(executor, node, samples, joints):
    from hakoniwa_dobot.interfaces import DEFAULT_API, SERVICES, service_name

    def services_ready():
        available = dict(node.get_service_names_and_types_by_node("dobot_virtual_services", "/"))
        return all(
            available.get(service_name(DEFAULT_API, s)) == [f"dobot_msgs_v4/srv/{s}"]
            for s in SERVICES
        )

    wait_until(executor, services_ready, 10, "virtual Dobot services")
    verify_graph(node, True)
    first = get_positions(samples[-1], joints)["joint1"]
    samples.clear()
    command = [
        sys.executable,
        ROOT / "tools/dobot/virtual_ros_roundtrip.py",
        "--confirm-virtual",
        "--base-axis-only",
    ]
    with subprocess.Popen(command) as child:
        try:
            wait_until(executor, lambda: child.poll() is not None, 60, "Dobot round trip")
            if child.returncode:
                raise RuntimeError(f"Dobot round trip exited with {child.returncode}")
        finally:
            if child.poll() is None:
                child.kill()
    positions = [get_positions(sample, joints)["joint1"] for sample in samples.copy()]
    if not positions or max(positions) - first < math.radians(1):
        raise RuntimeError("No joint1 motion on /joint_states_robot")
    print(
        f"[OK] /joint_states_robot joint1 changed by {math.degrees(max(positions) - first):.2f} deg"
    )


def joint_state_topic(config):
    # PDU-ROS resolves output names (e.g. /joint_states -> /pdu/joint_states)
    # when loading the binding. Use the same resolved topic as the publisher.
    outputs = [
        binding.topic
        for binding in config.bindings
        if binding.direction == "pdu_to_ros" and binding.pdu_type == "sensor_msgs/JointState"
    ]
    if len(outputs) != 1:
        raise ValueError(f"Expected one JointState output, got {outputs}")
    return outputs[0]


def main(robot):
    check_isolation()
    from collections import deque
    import rclpy
    from rclpy.executors import MultiThreadedExecutor
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.signals import SignalHandlerOptions
    from sensor_msgs.msg import JointState
    from hakoniwa_pdu_ros.bridge_node import HakoniwaRosBridgeNode
    from hakoniwa_pdu_ros.config_loader import load_config

    sys.path.insert(0, str(ROOT / "ros2_packages/hakoniwa_arm_samples"))
    from hakoniwa_arm_samples.trajectory_file import load_trajectory_file

    work = Path(os.environ["HAKONIWA_WORK_DIR"])
    recipe = work / "recipes" / f"{robot}-joint-trajectory-control"
    joints, points = load_trajectory_file(ROOT / "recipes" / robot / "demo-trajectory.json")
    dobot = robot == "nova5"
    topic = "/joint_states_robot" if dobot else "/joint_states"
    config = load_config(recipe / "config/ros2-tcp/ros/binding.json")
    source = joint_state_topic(config)
    print(f"ROS JointState mapping: {source} -> {topic}")
    remaps = ["--ros-args", "-r", f"{source}:={topic}"]
    if dobot:
        from hakoniwa_dobot.interfaces import DEFAULT_API, SERVICES, VIRTUAL_API, service_name

        remaps += ["-r", "hakoniwa_pdu_ros_service_server:__node:=dobot_virtual_services"]
        for service in SERVICES:
            remaps += [
                "-r",
                f"{service_name(VIRTUAL_API, service)}:={service_name(DEFAULT_API, service)}",
            ]

    # Own the context and close both installed Bridge nodes before ROS shutdown.
    with ExitStack() as stack:
        rclpy.init(args=remaps, signal_handler_options=SignalHandlerOptions.NO)
        stack.callback(rclpy.try_shutdown)
        executor = MultiThreadedExecutor(num_threads=4)

        def add(node):
            stack.callback(node.destroy_node)
            executor.add_node(node)
            return node

        add(HakoniwaRosBridgeNode(config))
        if dobot:
            add(dobot_server(work))
        probe = add(rclpy.create_node("arm_motion_probe"))
        stack.callback(executor.shutdown)
        samples = deque(maxlen=4096)
        probe.create_subscription(
            JointState, topic, lambda msg: samples.append(msg), qos_profile_sensor_data
        )
        wait_until(executor, lambda: bool(samples), 15, topic)
        get_positions(samples[-1], joints)
        print(f"[OK] {robot} received {topic} on domain {os.environ['ROS_DOMAIN_ID']}")
        if dobot:
            dobot_test(executor, probe, samples, joints)
        else:
            trajectory_test(executor, probe, samples, joints, points)
    print(f"[OK] {robot} ROS nodes stopped")


if __name__ == "__main__":
    main(sys.argv[1])
