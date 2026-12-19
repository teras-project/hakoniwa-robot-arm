"""Run a headless arm and its ROS 2 probes in a private Linux namespace."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


def read(path):
    return json.loads(path.read_text())


def validate_install(ros, *, require_headless=True):
    marker = read(ros.workspace / "ros-workspace.json")
    if (
        marker["status"] != "installed"
        or marker["identity"].get("owner") != str(getattr(ros, "workspace_owner", ros.recipe))
        or marker["identity"].get("ros_distro") != ros.distro
    ):
        raise RuntimeError("Select the completed ROS workspace for this arm with HAKONIWA_ROS2_WS.")
    assets = read(ros.recipe / "config/launcher.json")["assets"]
    by_name = {a["name"]: a for a in assets}
    plant = by_name.get(f"{ros.robot}-plant", {})
    bridge = by_name.get(f"{ros.robot}-ros2-tcp-bridge", {})
    target = "robot-arm-dobot-asset" if ros.dobot else "robot-arm-hakoniwa-asset"
    suffix = ".exe" if sys.platform == "win32" else ""
    tcp = ros.recipe / "config/ros2-tcp"
    manifests = [
        ["--manifest", str(ros.recipe / "config" / name)]
        for name in ("asset-manifest.json", "asset-manifest-environment.json")
    ]
    if (
        len(assets) != 2
        or plant.get("command") != str(ros.recipe / "build/bin" / (target + suffix))
        or plant.get("args", [])[:2] not in manifests
        or (require_headless and "--no-viewer" not in plant["args"])
        or bridge.get("command") != str(ros.work / ("foundation/install/bin/hakoniwa-pdu-web-bridge" + suffix))
        or bridge.get("args", [])[:2] != ["--config-root", str(tcp)]
    ):
        if require_headless:
            raise RuntimeError(
                "Expected a headless virtual plant and ROS TCP bridge. Reinstall with --headless."
            )
        raise RuntimeError(
            f"Expected a virtual plant and ROS TCP bridge. Reinstall with --ros2 {ros.distro}."
        )
    server = read(tcp / "comm/tcp-server.json")["local"]
    client = read(tcp / "comm/tcp-client.json")["remote"]
    if server != client or server["address"] != "127.0.0.1":
        raise RuntimeError("Only a loopback TCP bridge is allowed.")
    if ros.dobot:
        rpc = ros.work / "dobot-services/rpc"
        if plant["args"][2:6] != [
            "--service-config",
            str(rpc / "rpc-server-services.json"),
            "--rpc-endpoint",
            str(rpc / "endpoints/dobot_virtual.json"),
        ]:
            raise RuntimeError("Expected this arm's virtual RPC configuration.")
        endpoints = read(ros.work / "dobot-services/transport.json")["endpoints"]
        local = endpoints["dobot_virtual"]["local"]
        if local != endpoints["dobot_ros"]["remote"] or local["address"] != "127.0.0.1":
            raise RuntimeError("Only a loopback virtual Dobot RPC endpoint is allowed.")


def bubblewrap(ros, isolated, output):
    if not shutil.which("bwrap", path="/usr/bin:/bin"):
        raise RuntimeError(
            "Install bubblewrap to isolate the ROS test (sudo apt install bubblewrap)."
        )
    return [
        "bwrap",
        "--die-with-parent",
        "--unshare-user",
        "--unshare-net",
        "--unshare-ipc",
        "--unshare-pid",
        "--ro-bind",
        "/",
        "/",
        "--dev",
        "/dev",
        "--tmpfs",
        "/dev/shm",
        "--proc",
        "/proc",
        "--tmpfs",
        "/run",
        "--tmpfs",
        isolated[0],
        "--tmpfs",
        isolated[1],
        "--bind",
        output,
        ros.recipe / "logs",
        "--chdir",
        ros.recipe / "logs",
    ]


def smoke(ros):
    validate_install(ros)
    # Mask file-backed Hakoniwa shared memory and Launcher sessions as well as
    # DDS shared memory. A test must never start, stop or reuse a host session.
    mmap = ros.work / "foundation/runtime/mmap"
    config = read(ros.work / "foundation/config/cpp_core_config.json")
    if config.get("shm_type") != "mmap" or config.get("core_mmap_path") != str(mmap):
        raise RuntimeError("Unexpected Foundation shared memory configuration")
    isolated = [mmap, ros.recipe / "runtime"]
    for directory in [*isolated, ros.recipe / "logs"]:
        directory.mkdir(parents=True, exist_ok=True)
    docker_parent = os.environ.get("HAKO_DOCKER_PARENT_NETNS")
    if docker_parent is None:
        output = Path(tempfile.mkdtemp(prefix="ros2-test-", dir=ros.work))
    else:
        # docker/arm.bash supplies the private mounts and a fresh log directory.
        # run_isolated checks the host namespace and loopback before launch.
        if not Path("/.dockerenv").is_file() or not all(d.is_mount() for d in isolated):
            raise RuntimeError("Missing Docker isolation. Run docker/arm.bash test.")
        output = ros.recipe / "logs"
    print(f"ROS 2 test logs: {output}", flush=True)
    env = {
        key: ros.installer.env[key]
        for key in (
            "HAKONIWA_COMPOSER",
            "HAKONIWA_FOUNDATION_SOURCE_ROOT",
            "HAKONIWA_WORK_DIR",
            "HAKONIWA_ROS2_WS",
            "HAKONIWA_MUJOCO_ROBOTS_ROOT",
            "HAKONIWA_ROBOT_RUNTIME_ROOT",
            "HAKONIWA_MBODY_REGISTRY_ROOT",
        )
    }
    env.update(
        PATH="/usr/bin:/bin",
        HOME="/run",
        TMPDIR="/run",
        PYTHONUNBUFFERED="1",
        PYTHONDONTWRITEBYTECODE="1",
        ROS_DOMAIN_ID={"nova5": "81", "fr5": "82", "so101": "83"}[ros.robot],
        HAKO_PARENT_NETNS=docker_parent or os.readlink("/proc/self/ns/net"),
    )
    if ros.distro == "humble":
        env["ROS_LOCALHOST_ONLY"] = "1"
    else:
        env["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"
    command = [ros.installer.python, Path(__file__).resolve(), ros.robot]
    if docker_parent is None:
        command = bubblewrap(ros, isolated, output) + command
    log = output / "test.log"
    try:
        with log.open("w") as stream:
            subprocess.run(
                command,
                cwd=output,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=210 if ros.dobot else 150,
                check=True,
            )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"Isolated test failed with exit code {exc.returncode}. See {log}"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"ROS 2 test timed out after {exc.timeout}s. See {log}") from exc
    finally:
        print(log.read_text(errors="replace"), flush=True)


def run_isolated(robot):
    from common import arm
    from control.ros2_motion import check_isolation

    check_isolation()
    arm.select_robot(robot, robot)
    foundation, workspace = arm.workspace_and_foundation()
    env = arm.environment(foundation, workspace)
    status = arm.launcher_command(foundation, workspace, "status")
    work = Path(os.environ["HAKONIWA_WORK_DIR"])
    overlays = [Path(os.environ["HAKONIWA_ROS2_WS"]) / "activate.bash"]
    if robot == "nova5":
        overlays.extend(
            [
                work / "dobot-ros/install/setup.bash",
                work / "dobot-types/activate.bash",
                work / "dobot-apps/install/setup.bash",
            ]
        )
    if arm.launch(foundation, workspace, env):
        log = Path(str(arm.session_file(workspace)) + ".log")
        if log.is_file():
            print(log.read_text(errors="replace")[-3000:])
        raise RuntimeError("Failed to start virtual Launcher")
    try:
        if arm.wait_for_demo(foundation, workspace, env):
            raise RuntimeError("Virtual plant or bridge not ready")
        # Source ROS in a separate process, outside Foundation's Python environment.
        subprocess.run(
            [
                "bash",
                "-c",
                'while [[ $1 != -- ]]; do source "$1" || exit $?; shift; done; shift; exec "$@"',
                "ros-test",
                *overlays,
                "--",
                "python",
                arm.TOOLS_DIR / "control/ros2_motion.py",
                robot,
            ],
            check=True,
            timeout=160 if robot == "nova5" else 90,
        )
        if arm.state(status, env) != "RUNNING":
            raise RuntimeError("Launcher exited during ROS test")
        for suffix in ("out", "err"):
            path = workspace.recipe_logs / f"{robot}-plant.{suffix}"
            text = path.read_text(errors="replace").lower()
            if "simulation is unstable" in text or "nan, inf or huge value" in text:
                raise RuntimeError(f"MuJoCo instability in {path}")
    finally:
        stop = arm.run(arm.launcher_command(foundation, workspace, "terminate"), env=env)
        for _ in range(20):
            if not stop and arm.state(status, env) == "TERMINATED":
                print(f"[OK] {robot} Launcher TERMINATED")
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("Launcher did not terminate")


if __name__ == "__main__":
    run_isolated(sys.argv[1])
