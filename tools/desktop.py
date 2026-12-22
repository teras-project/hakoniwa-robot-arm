"""Build and operate native virtual plants with an isolated Docker Desktop ROS graph."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import standalone
from desktop_relay import forward
from install_ros2 import RosInstaller
from recipe.ros2_smoke import validate_install
from shared_install import exclusive

IMAGE = "hakoniwa-arm-dev:jazzy"


def docker(*args, output=False, **kwargs):
    result = subprocess.run(["docker", *args], check=True, text=True,
                            stdout=subprocess.PIPE if output else None, **kwargs)
    if output:
        return result.stdout.strip()


def bind(path, dest):
    if "," in str(path) or not path.is_dir():
        raise ValueError(f"Expected a directory without commas: {path}")
    return f"type=bind,src={path},dst={dest},readonly"


def build_options():
    # Keep the image default unless the caller opts into a specific job count.
    jobs = os.environ.get("HAKONIWA_DESKTOP_BUILD_JOBS")
    if not jobs:
        return []
    if not jobs.isascii() or not jobs.isdecimal() or int(jobs) < 1:
        raise ValueError("HAKONIWA_DESKTOP_BUILD_JOBS must be a positive integer")
    return ["--env", f"CMAKE_BUILD_PARALLEL_LEVEL={jobs}", "--env", f"MAKEFLAGS=-j{jobs}"]


class Desktop(RosInstaller):
    def __init__(self, installer):
        super().__init__(installer, ROOT, installer.work / "ros2", desktop=True)
        self.workspace_owner = f"/work/recipes/{self.recipe.name}"
        identity = json.dumps([str(self.work), self.revisions()], sort_keys=True)
        self.volume = "arm-jazzy-" + hashlib.sha256(identity.encode()).hexdigest()[:24]
        self.image_record = self.work / "desktop-image.txt"

    @contextmanager
    def container(self, build=False):
        name = f"arm-{self.robot}-{uuid.uuid4().hex}"
        config = self.recipe / "config/ros2-tcp"
        options = ["--mount", bind(ROOT, "/arm"),
                   "--mount", bind(config, f"{self.workspace_owner}/config/ros2-tcp"),
                   "--env", "HAKONIWA_WORK_DIR=/work", "--env", "HAKONIWA_ROS2_TCP_BIND=127.0.0.1",
                   "--env", "PYTHONDONTWRITEBYTECODE=1"]
        if build:
            options += ["--mount", bind(self.sources, "/pinned")]
        else:
            docker("volume", "inspect", self.volume, output=True)
            options += ["--network", "none", "--env", "ROS_DOMAIN_ID=82",
                        "--env", "ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST"]
        try:
            docker("run", "-d", "--rm", "--init", "--name", name, *options,
                   "--mount", f"type=volume,src={self.volume},dst=/work",
                   "--entrypoint", "sleep", self.image, "infinity")
            yield name
        finally:
            subprocess.run(["docker", "rm", "-f", name], check=False)

    def check_desktop(self, build):
        if docker("info", "--format", "{{.OSType}}", output=True) != "linux":
            raise RuntimeError("Start Docker Desktop in Linux container mode.")
        if build:
            docker("build", "-f", ROOT / "docker/Dockerfile.jazzy", "-t", IMAGE, ROOT / "docker")
            self.image = docker("image", "inspect", IMAGE, "--format", "{{.Id}}", output=True)
        else:
            self.image = self.image_record.read_text().strip()

    def isolation_reference(self, name):
        if docker("inspect", "-f", "{{.HostConfig.NetworkMode}}", name, output=True) != "none":
            raise RuntimeError("Expected network isolation for the ROS container")
        if platform.system() == "Linux":
            return os.readlink("/proc/self/ns/net")
        # Desktop runs the engine in a Linux VM. Compare two live namespaces,
        # since Linux can recycle an inode immediately after container exit.
        return docker("run", "--rm", "--entrypoint", "readlink", self.image,
                      "/proc/self/ns/net", output=True)

    def build(self):
        self.installer.inside("ROS TCP doctor", ROOT / "tools/recipe/ros2_tcp.py", "doctor",
                              "--robot", self.robot)
        self.export_inputs()
        if self.dobot:
            self.build_native(self.work / "dobot-types", self.work / "dobot-services",
                              self.sources / "hakoniwa-pdu-registry")
        validate_install(self, require_headless=False)
        self.image_record.write_text(self.image)

    def export_inputs(self):
        self.installer.stage = "Jazzy overlay"
        with self.container(build=True) as name:
            docker("exec", *build_options(), name, "python3", "/arm/tools/desktop_build.py", self.robot)
            self.workspace.mkdir(exist_ok=True)
            docker("cp", f"{name}:/work/ros2/ros-workspace.json", self.workspace)
            if self.dobot:
                for directory in ("dobot-types", "dobot-services"):
                    docker("cp", f"{name}:/work/{directory}", self.work)

    def motion(self):
        overlays = ["/work/ros2/activate.bash"]
        if self.dobot:
            overlays.extend(["/work/dobot-ros/install/setup.bash", "/work/dobot-types/activate.bash",
                             "/work/dobot-apps/install/setup.bash"])
        shell = "".join(f"source {path} || exit 1\n" for path in overlays)
        with self.container() as name:
            for port in ([54001, 54020] if self.dobot else [54001]):
                ready = threading.Event()
                threading.Thread(target=forward, args=(name, port, ready), daemon=True).start()
                if not ready.wait(15):
                    raise RuntimeError(f"Failed to start loopback relay for {port}")
            reference = self.isolation_reference(name)
            shell += "export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST\n"
            docker("exec", "--env", f"HAKO_PARENT_NETNS={reference}", name, "bash", "-c",
                   shell + f"exec python /arm/tools/control/ros2_motion.py {self.robot}", timeout=180)


def expect_state(inst, wanted):
    for _ in range(20):
        status = inst.session_command("status", capture=True).strip().splitlines()
        if status and json.loads(status[-1]).get("state") == wanted:
            return
        time.sleep(0.25)
    raise RuntimeError(f"Expected launcher state {wanted}")


def operate(inst, action):
    ros = inst.ros
    if action in ("status", "stop"):
        inst.control()
        if action == "stop":
            expect_state(inst, "TERMINATED")
        return
    if action != "control":
        inst.ensure_stopped()
    ros.check_desktop(action == "install")
    if action == "install":
        if inst.windows:
            import standalone_windows

            inst.vcpkg = standalone_windows.check_host(inst.work)
        else:
            standalone.check_host()
        inst.prepare_sources()
        inst.install()
        return
    inst.doctor()
    if action == "control":
        expect_state(inst, "RUNNING")
        ros.motion()
        return
    validate_install(ros, require_headless=action == "test")
    try:
        inst.inside("Start simulator", inst.cli, "start")
        expect_state(inst, "RUNNING")
        if action == "start":
            return
        ros.motion()
        expect_state(inst, "RUNNING")
        for suffix in ("out", "err"):
            log = (ros.recipe / f"logs/{ros.robot}-plant.{suffix}").read_text(errors="replace").lower()
            if "simulation is unstable" in log or "nan, inf or huge value" in log:
                raise RuntimeError("Unstable virtual plant")
    except BaseException:
        if inst.session.exists():
            inst.session_command("terminate")
        raise
    inst.session_command("terminate")
    expect_state(inst, "TERMINATED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "test", "start", "control", "status", "stop"])
    parser.add_argument("--robot", choices=standalone.ROBOTS, default="nova5")
    parser.add_argument("--headless", action="store_true")
    selected = parser.parse_args()
    if selected.headless and selected.action != "install":
        parser.error("--headless is an installation option")
    if platform.system() not in ("Darwin", "Linux", "Windows"):
        parser.error("Use Apple Silicon macOS, Windows x64 or Ubuntu with Linux containers")
    root = ROOT.parent / "work-desktop" / selected.robot
    command = {"install": ["install", "--non-interactive"], "test": ["test", "--smoke"],
               "control": ["test", "--smoke"]}.get(selected.action, ["run", selected.action])
    args = standalone.arguments([*command, "--robot", selected.robot, "--work-dir", str(root),
                                 *(["--headless"] if selected.headless else [])])
    inst = standalone.Installer(args)
    inst.ros = Desktop(inst)
    # Keep Desktop reports distinct from native ROS installations.
    args.ros2 = "desktop-jazzy"
    with exclusive(root):
        operate(inst, selected.action)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Desktop integration failed: {error}")
