"""Provision ROS 2 on the host, sourcing ROS overlays only in child shells."""

import json
import os
import platform
import shlex
import subprocess
import tempfile
import sys
from pathlib import Path

from recipe import ros2_workspace

ROS_PREFIX = Path("/opt/ros")
PYTHON = Path("/usr/bin/python3")
DOBOT = "DOBOT_6Axis_ROS2_V4"
ROS_HOSTS = {
    "humble": ("22.04", (3, 10)),
    "jazzy": ("24.04", (3, 12)),
}
WORK_OUTPUTS = (
    "foundation", "recipes", "profiles", "dobot-ros", "dobot-apps", "dobot-types",
    "dobot-services", "dobot-rpc-build", "dobot-rpc-native",
)


class RosInstaller:
    def __init__(self, installer, root, workspace, *, desktop=False):
        self.distro = "jazzy" if desktop else installer.args.ros2
        self.setup = ROS_PREFIX / self.distro / "setup.bash"
        self.ubuntu, self.python_version = ROS_HOSTS[self.distro]
        if platform.system() != "Linux" and not desktop:
            raise RuntimeError(f"--ros2 {self.distro} requires an Ubuntu {self.ubuntu} host.")
        self.installer = installer
        self.root = root
        self.work = installer.work
        self.workspace = workspace
        self.robot = installer.args.robot
        self.dobot = self.robot == "nova5"
        self.recipe = self.work / "recipes" / installer.runtime.stem
        self.sources = self.work / "sources" / self.robot / "ros2"
        installer.env.update(
            HAKONIWA_ROS2_WS=str(workspace),
            HAKONIWA_ROS2_TCP_HOST="127.0.0.1",
            HAKONIWA_ROS2_TCP_BIND="127.0.0.1",
        )

    def check_host(self):
        label = self.distro.capitalize()
        self.installer.stage = f"ROS 2 {label} prerequisites"
        if os.environ.get("HAKONIWA_WORKSPACE_ACTIVE") == "1" or any(
            os.environ.get(key) for key in ("ROS_DISTRO", "AMENT_PREFIX_PATH", "VIRTUAL_ENV")
        ):
            raise RuntimeError("Use a fresh shell without ROS, Foundation or a Python venv active.")
        packages = ["rclpy", "ros2cli", "ros2pkg", "ros2run"]
        packages.extend(["sensor_msgs", "trajectory_msgs", "geometry_msgs", "std_msgs"])
        if self.dobot:
            packages.extend(["ament_cmake", "rclcpp", "ros2launch", "launch_ros"])
            packages.extend(["rosidl_default_generators", "rosidl_default_runtime"])
        missing = [
            f"ros-{self.distro}-" + name.replace("_", "-")
            for name in packages
            if not (self.setup.parent / "share" / name / "package.xml").is_file()
        ]
        if not self.setup.is_file() or missing:
            raise RuntimeError(
                f"Install ROS 2 {label} (ros-{self.distro}-ros-base). Missing: "
                + ", ".join(missing or [str(self.setup)])
            )
        probe = subprocess.run(
            [
                PYTHON,
                "-I",
                "-B",
                "-c",
                "import sys, sysconfig, colcon_core, colcon_ros, ensurepip\n"
                "from pathlib import Path\n"
                f"sys.exit(sys.version_info[:2] != {self.python_version}\n"
                '         or not (Path(sysconfig.get_path("include")) / "Python.h").is_file())',
            ],
            capture_output=True,
        )
        if probe.returncode:
            raise RuntimeError(
                f"Use Ubuntu {self.ubuntu}'s /usr/bin/python3 "
                f"(Python {'.'.join(map(str, self.python_version))}) for ROS 2 {label}. "
                "Install python3-colcon-common-extensions, python3-venv and python3-dev."
            )
        ws = ros2_workspace.resolve_workdir(self.workspace)
        # Never let colcon or the ROS venv write into native builds or source checkouts.
        reserved = (
            *WORK_OUTPUTS, "sources", "generations", "active-profiles", self.installer.ros_work_identity.name, self.installer.report.name,
        )
        if self.work.is_relative_to(ws) or any(ws.is_relative_to(self.work / name) for name in reserved):
            raise ValueError("Select a separate generated directory for HAKONIWA_ROS2_WS.")
        ros2_workspace.check_workspace(ws, self.distro, self.recipe)
        identities = [
            path for path in (self.installer.ros_work_identity, self.installer.report) if path.exists()
        ]
        for path in identities:
            self.installer.check_identity_file(path)
        if (
            not identities
            and not (ws / "ros-workspace.json").is_file()
            and any((self.work / name).exists() for name in WORK_OUTPUTS)
        ):
            raise ValueError(
                "Unidentified build files in HAKONIWA_WORK_DIR. Select a fresh work directory."
            )
        print(f"[OK] ROS 2 {label} ({self.robot}), workspace: {ws}")

    def reserve_work_dir(self):
        marker = self.installer.ros_work_identity
        if not marker.exists():
            self.work.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.work, prefix=".ros-install-") as temporary:
                identity = Path(temporary) / marker.name
                identity.write_text(json.dumps({"robot": self.robot, "ros2": self.distro}) + "\n")
                try:
                    # Publish the complete record without replacing a competing installer's claim.
                    os.link(identity, marker)
                except FileExistsError:
                    pass
        self.installer.check_identity_file(marker)

    def revisions(self):
        # ROS uses its own core-free Endpoint, separate from the Foundation pin.
        names = ["hakoniwa-pdu-endpoint", "hakoniwa-pdu-ros"]
        if self.dobot:
            names.extend([DOBOT, "hakoniwa-pdu-rpc", "hakoniwa-pdu-registry"])
        return {name: ros2_workspace.SOURCES[name] for name in names}

    def prepare_sources(self):
        for name, revision in self.revisions().items():
            org = "Dobot-Arm" if name == DOBOT else "hakoniwalab"
            self.installer.checkout(
                f"ros2/{name}",
                self.sources / name,
                f"https://github.com/{org}/{name}.git",
                revision,
            )

    def ros_command(self, overlays, *command):
        setup = "".join(f"source {shlex.quote(str(path))} || exit $?\n" for path in overlays)
        self.installer.run("bash", "-c", setup + 'exec "$@"', "ros-build", *command, cwd=self.work)

    def colcon(self, overlays, output, base, packages):
        self.ros_command(
            overlays,
            PYTHON,
            "-m",
            "colcon",
            "--log-base",
            output / "log",
            "build",
            "--base-paths",
            *(base / name for name in packages),
            "--build-base",
            output / "build",
            "--install-base",
            output / "install",
            "--packages-select",
            *packages,
            "--cmake-args",
            f"-DPython3_EXECUTABLE={PYTHON}",
            # Humble's rosidl_generator_py still uses FindPythonInterp.
            f"-DPYTHON_EXECUTABLE={PYTHON}",
        )

    def build(self):
        self.installer.inside(
            "ROS TCP doctor",
            self.root / "tools/recipe/ros2_tcp.py",
            "doctor",
            "--robot",
            self.robot,
        )
        self.build_overlay()

    def build_overlay(self):
        overlays = [self.setup]
        args = []
        if self.dobot:
            self.installer.stage = "Dobot ROS interfaces and demo"
            self.colcon(
                overlays,
                self.work / "dobot-ros",
                self.sources / DOBOT,
                ["dobot_msgs_v4", "dobot_demo"],
            )
            overlays.append(self.work / "dobot-ros/install/setup.bash")
            args = [
                "--with-rpc",
                "--rpc-src",
                self.sources / "hakoniwa-pdu-rpc",
                "--pdu-registry-src",
                self.sources / "hakoniwa-pdu-registry",
            ]
        self.installer.stage = "ROS workspace build and doctor"
        self.ros_command(
            overlays,
            PYTHON,
            self.root / "tools/recipe/ros2_workspace.py",
            "build",
            "--workdir",
            self.workspace,
            "--ros-distro",
            self.distro,
            "--owner",
            self.recipe,
            "--endpoint-src",
            self.sources / "hakoniwa-pdu-endpoint",
            "--pdu-ros-src",
            self.sources / "hakoniwa-pdu-ros",
            *args,
        )
        if self.dobot:
            self.build_dobot()

    def build_dobot(self):
        self.installer.stage = "Dobot PDU types and virtual services"
        types = self.work / "dobot-types"
        services = self.work / "dobot-services"
        apps = self.work / "dobot-apps"
        registry = self.sources / "hakoniwa-pdu-registry"
        overlays = [self.workspace / "activate.bash", self.work / "dobot-ros/install/setup.bash"]
        self.ros_command(
            overlays,
            "python",
            self.root / "tools/dobot/generate_types.py",
            "--dobot-src",
            self.sources / DOBOT,
            "--registry",
            registry,
            "--output",
            types,
        )
        overlays.append(types / "activate.bash")
        self.ros_command(overlays, "python", self.root / "tools/dobot/check_packets.py")
        self.colcon(
            overlays, apps, self.root / "ros2_packages", ["hakoniwa_dobot", "hakoniwa_arm_samples"]
        )
        overlays.append(apps / "install/setup.bash")
        for base, package, command in (
            (self.workspace, "hakoniwa_pdu_ros", "service-server"),
            (self.work / "dobot-ros", "dobot_demo", "demo"),
            (apps, "hakoniwa_arm_samples", "control"),
            (apps, "hakoniwa_dobot", "configure"),
        ):
            executable = base / "install" / package / "lib" / package / command
            if not os.access(executable, os.X_OK):
                raise RuntimeError(f"Missing ROS executable: {executable}")
        self.ros_command(
            overlays,
            "ros2",
            "run",
            "hakoniwa_dobot",
            "configure",
            "--output",
            services,
            "--offset-dir",
            types / "pdu/offset",
            "--address",
            "127.0.0.1",
        )

        self.build_native(types, services, registry)

    def build_native(self, types, services, registry):
        self.installer.stage = "Native RPC and virtual Dobot asset"
        self.installer.env.setdefault("CMAKE_BUILD_PARALLEL_LEVEL", "2")
        run = self.installer.run
        build = self.work / "dobot-rpc-build"
        prefix = self.work / "dobot-rpc-native"
        windows = sys.platform == "win32"
        config = ["--config", "Release"] if windows else []
        generator = []
        if windows:
            import standalone_windows

            generator = ["-G", standalone_windows.toolchain()[0], "-A", "x64",
                         f"-DFETCHCONTENT_BASE_DIR={self.work / 'fc/rpc'}"]
        run(
            "cmake",
            "-S",
            self.sources / "hakoniwa-pdu-rpc",
            "-B",
            build,
            *generator,
            f"-DHAKO_PDU_ENDPOINT_PREFIX={self.work / 'foundation/install'}",
            f"-DHAKONIWA_PDU_REGISTRY_DIR={registry}",
            f"-DCMAKE_INSTALL_PREFIX={prefix}",
            "-DCMAKE_INSTALL_LIBDIR=lib",
            "-DHAKO_PDU_RPC_BUILD_TESTS=OFF",
            "-DHAKO_PDU_RPC_BUILD_EXAMPLES=OFF",
        )
        run("cmake", "--build", build, *config)
        run("cmake", "--install", build, *config)
        asset = self.recipe / "build"
        run(
            "cmake",
            "-S",
            self.root,
            "-B",
            asset,
            "-DHAKO_ARM_ENABLE_DOBOT=ON",
            f"-DHAKO_DOBOT_PDU_DIR={types}",
            f"-Dhakoniwa_pdu_rpc_DIR={prefix / 'lib/cmake/hakoniwa_pdu_rpc'}",
        )
        run("cmake", "--build", asset, "--target", "robot-arm-dobot-asset", *config)
        binary = asset / "bin/robot-arm-dobot-asset"
        if windows:
            binary = binary.with_suffix(".exe")
            standalone_windows.mujoco_version(binary, run)
        run(
            sys.executable if windows else PYTHON,
            self.root / "tools/dobot/adapt_launcher.py",
            "--launcher",
            self.recipe / "config/launcher.json",
            "--binary",
            binary,
            "--services",
            services / "rpc/rpc-server-services.json",
            "--endpoint",
            services / "rpc/endpoints/dobot_virtual.json",
        )
