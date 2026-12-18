"""Offline tests for ROS integration safeguards. No installed ROS needed."""

import json
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.control import ros2_motion as motion
from tools.recipe import ros2_smoke as smoke


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data))


@pytest.fixture
def nova(tmp_path):
    recipe = tmp_path / "recipes/nova5-joint-trajectory-control"
    ws = tmp_path / "ros2"
    write(
        ws / "ros-workspace.json",
        {"status": "installed", "identity": {"owner": str(recipe), "ros_distro": "jazzy"}},
    )
    tcp = recipe / "config/ros2-tcp"
    rpc = tmp_path / "dobot-services/rpc"
    assets = [
        {
            "name": "nova5-plant",
            "command": str(recipe / "build/bin/robot-arm-dobot-asset"),
            "args": [
                "--manifest",
                str(recipe / "config/asset-manifest.json"),
                "--service-config",
                str(rpc / "rpc-server-services.json"),
                "--rpc-endpoint",
                str(rpc / "endpoints/dobot_virtual.json"),
                "--no-viewer",
            ],
        },
        {
            "name": "nova5-ros2-tcp-bridge",
            "command": str(tmp_path / "foundation/install/bin/hakoniwa-pdu-web-bridge"),
            "args": ["--config-root", str(tcp)],
        },
    ]
    write(recipe / "config/launcher.json", {"assets": assets})
    address = {"address": "127.0.0.1", "port": 54001}
    write(tcp / "comm/tcp-server.json", {"local": address})
    write(tcp / "comm/tcp-client.json", {"remote": address})
    write(
        tmp_path / "dobot-services/transport.json",
        {
            "endpoints": {
                "dobot_virtual": {"local": address},
                "dobot_ros": {"remote": address},
            }
        },
    )
    return SimpleNamespace(
        work=tmp_path, workspace=ws, recipe=recipe, robot="nova5", dobot=True, distro="jazzy"
    )


def test_environment_allowed_only_from_recipe_config(nova):
    path = nova.recipe / "config/launcher.json"
    data = smoke.read(path)
    args = data["assets"][0]["args"]
    args[1] = str(nova.recipe / "config/asset-manifest-environment.json")
    write(path, data)
    smoke.validate_install(nova, require_headless=False)
    smoke.validate_install(nova)
    args[1] = str(nova.work / "asset-manifest-environment.json")
    write(path, data)
    with pytest.raises(RuntimeError, match="virtual plant"):
        smoke.validate_install(nova, require_headless=False)


def test_validate_only_this_headless_arm(nova):
    smoke.validate_install(nova)
    nova.distro = "humble"
    with pytest.raises(RuntimeError, match="workspace"):
        smoke.validate_install(nova)
    nova.distro = "jazzy"
    path = nova.recipe / "config/launcher.json"
    data = smoke.read(path)
    data["assets"][0]["args"] = []
    write(path, data)
    with pytest.raises(RuntimeError, match="headless"):
        smoke.validate_install(nova)
    write(nova.workspace / "ros-workspace.json", {"status": "building"})
    with pytest.raises(RuntimeError, match="workspace"):
        smoke.validate_install(nova)


@pytest.mark.parametrize("rpc", [True, False])
def test_non_loopback_refused_before_launcher(nova, rpc, monkeypatch):
    if rpc:
        path = nova.work / "dobot-services/transport.json"
        data = smoke.read(path)
        data["endpoints"]["dobot_ros"]["remote"]["address"] = "192.0.2.1"
    else:
        path = nova.recipe / "config/ros2-tcp/comm/tcp-client.json"
        data = smoke.read(path)
        data["remote"]["address"] = "192.0.2.1"
    write(path, data)
    start = Mock()
    monkeypatch.setattr(smoke.subprocess, "run", start)
    with pytest.raises(RuntimeError, match="loopback"):
        smoke.smoke(nova)
    start.assert_not_called()


def test_docker_parent_alone_cannot_disable_host_isolation(nova, monkeypatch):
    mmap = nova.work / "foundation/runtime/mmap"
    write(
        nova.work / "foundation/config/cpp_core_config.json",
        {"shm_type": "mmap", "core_mmap_path": str(mmap)},
    )
    monkeypatch.setenv("HAKO_DOCKER_PARENT_NETNS", "net:[123]")
    start = Mock()
    monkeypatch.setattr(smoke.subprocess, "run", start)
    with pytest.raises(RuntimeError, match="Docker isolation"):
        smoke.smoke(nova)
    start.assert_not_called()


@pytest.mark.parametrize(
    ("variable", "value"),
    [("ROS_AUTOMATIC_DISCOVERY_RANGE", "LOCALHOST"), ("ROS_LOCALHOST_ONLY", "1")],
)
def test_host_network_and_external_interfaces_are_refused(monkeypatch, variable, value):
    monkeypatch.setenv("HAKO_PARENT_NETNS", os.readlink("/proc/self/ns/net"))
    monkeypatch.setenv(variable, value)
    monkeypatch.setattr(motion.socket, "if_nameindex", lambda: [(1, "lo")])
    with pytest.raises(RuntimeError, match="network"):
        motion.check_isolation()
    monkeypatch.setenv("HAKO_PARENT_NETNS", "other")
    motion.check_isolation()
    monkeypatch.setattr(motion.socket, "if_nameindex", lambda: [(1, "lo"), (2, "eth0")])
    with pytest.raises(RuntimeError, match="network"):
        motion.check_isolation()


def test_unknown_or_duplicate_nodes_are_never_allowed():
    node = Mock()
    names = [("arm_motion_probe", "/"), ("hakoniwa_pdu_ros_bridge", "/")]
    node.get_node_names_and_namespaces.return_value = names
    motion.verify_graph(node, False)
    with pytest.raises(RuntimeError, match="graph"):
        motion.verify_graph(node, True)
    names.append(("dobot_virtual_services", "/"))
    motion.verify_graph(node, True)
    for extra in ("dobot_real_driver", "dobot_twin_router", "other", "dobot_virtual_services"):
        node.get_node_names_and_namespaces.return_value = names + [(extra, "/")]
        with pytest.raises(RuntimeError, match="graph"):
            motion.verify_graph(node, True)


def test_joint_state_is_finite_and_matched_by_name():
    sample = SimpleNamespace(name=["b", "a"], position=[2, 1])
    assert motion.get_positions(sample, ["a", "b"]) == {"a": 1, "b": 2}
    for sample in [
        SimpleNamespace(name=["a", "a"], position=[1, 1]),
        SimpleNamespace(name=["b", "a"], position=[1, float("nan")]),
        SimpleNamespace(name=["b", "a"], position=[1]),
    ]:
        with pytest.raises(ValueError, match="JointState"):
            motion.get_positions(sample, ["a", "b"])


@pytest.mark.parametrize("topic", ["/pdu/joint_states", "/joint_states", "/robot/states"])
def test_remap_uses_the_topic_resolved_by_the_bridge(topic):
    state = SimpleNamespace(direction="pdu_to_ros", pdu_type="sensor_msgs/JointState", topic=topic)
    command = SimpleNamespace(direction="ros_to_pdu", pdu_type=state.pdu_type, topic="/input")
    config = SimpleNamespace(bindings=[command])
    with pytest.raises(ValueError, match="one JointState"):
        motion.joint_state_topic(config)
    config.bindings.append(state)
    assert motion.joint_state_topic(config) == topic
    config.bindings.append(state)
    with pytest.raises(ValueError, match="one JointState"):
        motion.joint_state_topic(config)


def test_readiness_timeout_names_missing_signal():
    with pytest.raises(TimeoutError, match="JointState"):
        motion.wait_until(Mock(), lambda: False, 0, "JointState")


def test_viewer_allowed_only_for_manual_virtual_operation(nova):
    path = nova.recipe / "config/launcher.json"
    data = smoke.read(path)
    data["assets"][0]["args"].remove("--no-viewer")
    write(path, data)
    smoke.validate_install(nova, require_headless=False)
    with pytest.raises(RuntimeError, match="headless"):
        smoke.validate_install(nova)
    data["assets"][0]["args"][-1] = "other.json"
    write(path, data)
    with pytest.raises(RuntimeError, match="virtual RPC"):
        smoke.validate_install(nova, require_headless=False)


def test_virtual_launch_requires_both_clean_exits():
    service = "[INFO] [service-server-1]: process has finished cleanly [pid 101]"
    bridge = "[INFO] [bridge-2]: process has finished cleanly [pid 102]"
    clean = service + "\n" + bridge
    motion.verify_launch_shutdown(0, clean)
    for code, log in [(1, clean), (0, service), (0, bridge), (0, clean + "\nKeyboardInterrupt"),
                      (0, clean + "\nprocess has died"), (0, clean + "\nescalating to SIGTERM")]:
        with pytest.raises(RuntimeError):
            motion.verify_launch_shutdown(code, log)


@pytest.mark.parametrize("second_timeout", [False, True])
def test_retry_only_one_lost_mode_reply(monkeypatch, second_timeout):
    first, second = Mock(), Mock()
    second.result.return_value = SimpleNamespace(res=0, robot_return="{4}")
    client = Mock()
    client.call_async.side_effect = [first, second]
    wait = Mock(side_effect=[TimeoutError(), TimeoutError() if second_timeout else None])
    monkeypatch.setattr(motion, "wait_until", wait)
    if second_timeout:
        with pytest.raises(TimeoutError):
            motion.check_disabled_mode(Mock(), client, Mock())
        second.cancel.assert_called_once()
    else:
        motion.check_disabled_mode(Mock(), client, Mock())
        second.cancel.assert_not_called()
    first.cancel.assert_called_once()
    assert client.call_async.call_count == 2


def test_unexpected_mode_fails_without_retry():
    client = Mock()
    client.call_async.return_value.result.return_value = SimpleNamespace(res=0, robot_return="{5}")
    with pytest.raises(RuntimeError, match="disabled"):
        motion.check_disabled_mode(Mock(), client, Mock())
    client.call_async.assert_called_once()
