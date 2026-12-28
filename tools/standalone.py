#!/usr/bin/env python3
"""Provision a robot arm using the Business Pack Workspace and Recipes."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ".\\install.ps1" if sys.platform == "win32" else "./install.sh"
RUN = ".\\run.ps1" if sys.platform == "win32" else "./run.sh"
TEST = ".\\test.ps1" if sys.platform == "win32" else "./test.sh"
ROBOTS = ("nova5", "fr5", "so101")
STANDALONE_ROBOTS = (*ROBOTS, "excavator", "iiwa14")
SENSOR_ADAPTER = "hakoniwa-sensor-adapter"
COMPOSER = "hakoniwa-business-pack"
RUNTIME = "hakoniwa-robot-runtime"


def robots_for(args):
    if args.ros2 or args.shared_root or args.gamepad or platform.system() not in ("Linux", "Darwin"):
        return ROBOTS
    return STANDALONE_ROBOTS


def install_options(args, robot):
    selected = argparse.Namespace(**vars(args))
    selected.robot = robot
    selected.all = selected.list = False
    if robot == "excavator":
        selected.environment = "no"
    if selected.doctor:
        selected.action = "doctor"
    return selected


def arguments(argv=None):
    from install_ros2 import ROS_HOSTS

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    install = commands.add_parser(
        "install", prog=INSTALL, help="install a robot arm",
        epilog="--list and --all select Nova5, FR5 and SO-101. Ubuntu 24.04 and Apple Silicon "
               "macOS also include mobile Excavator and iiwa 14 unless --shared-root, --ros2 "
               "or --gamepad is used. Sensors and RPC require --robot.",
    )
    test = commands.add_parser("test", prog=TEST, help="check an installed arm")
    test.add_argument(
        "--smoke", action="store_true", required=True, help="check headless motion and shutdown"
    )
    test.set_defaults(non_interactive=True, check=False)
    run = commands.add_parser(
        "run",
        prog=RUN,
        description="Control the installed simulator. Start ROS nodes separately.",
        epilog="Use the same --robot, --ros2 and work directory as the installation.",
    )
    run.add_argument("operation", choices=("start", "status", "stop"))
    run.set_defaults(non_interactive=True, check=False)
    parser.set_defaults(rpc_service_config=None, rpc_manifest=None, rpc_client=None)
    for command in (install, run):
        command.add_argument("--rpc-service-config", type=Path, help="SO-101 Core service definition")
    install.add_argument("--rpc-manifest", type=Path, help="SO-101 manifest with matching RPC services")
    install.add_argument("--rpc-client", type=Path, help="start this executable before Core with the service file")
    for command in (install, test, run):
        selection = command.add_mutually_exclusive_group()
        selection.add_argument("--robot", choices=STANDALONE_ROBOTS, help="default: nova5")
        if command is install:
            selection.add_argument("--all", action="store_true", help="install robots in --list order")
            selection.add_argument("--list", action="store_true", help="show status and paths, including missing robots")
        command.add_argument("--gamepad", action="store_true", help="use the standalone DualSense launcher")
        command.add_argument("--sensors", action="store_true", help="use standalone reference sensors")
        command.add_argument("--ros2", choices=ROS_HOSTS, help="use the host ROS 2 integration")
        command.add_argument("--shared-root", type=Path, help="shared standalone workspace")
        command.add_argument("--work-dir", type=Path, help="override this robot's work directory")
        command.add_argument(
            "--inherit-env", action="store_true", help="honor HAKONIWA_* and HAKO_* overrides"
        )
    mode = install.add_mutually_exclusive_group()
    for scope in ("common", "cache", "all"):
        mode.add_argument(f"--clean-{scope}", dest="cleanup", action="store_const", const=scope,
                          help=f"remove managed shared outputs ({scope}) and exit")
    mode.add_argument("--update", action="store_true", help="reconcile pinned standalone sources")
    install.add_argument("--dry-run", action="store_true", help="show required steps without writing")
    mode.add_argument("--force", action="store_true", help="run all installation steps")
    mode.add_argument("--doctor", action="store_true", help="validate an existing installation")
    mode.add_argument("--clean", action="store_true", help="rebuild this robot's CMake build tree")
    mode.add_argument("--check", action="store_true", help="check host tools only (offline)")
    install.add_argument(
        "--environment", type=str.lower, choices=("yes", "no"), default="yes",
        help="include the robot workspace and collision objects (default: yes)",
    )
    install.add_argument("--headless", action="store_true", help="disable the MuJoCo viewer")
    install.add_argument(
        "--non-interactive", action="store_true", help="disable input and Git/pip prompts"
    )
    args = parser.parse_args(argv)
    if args.robot and getattr(args, "cleanup", None):
        parser.error("shared cleanup affects every robot, omit --robot")
    multiple = args.action == "install" and (args.all or args.list)
    if not multiple:
        args.robot = args.robot or "nova5"
    if args.action == "install":
        if args.dry_run and (args.check or args.doctor or args.force or args.update or args.clean):
            parser.error("--dry-run supports install or shared cleanup")
        if args.cleanup and (not args.shared_root or args.ros2 or args.work_dir or args.inherit_env
                             or args.all or args.list or sys.platform == "win32"):
            parser.error("shared cleanup requires --shared-root on a standalone POSIX installation")
    if args.rpc_service_config or args.rpc_manifest or args.rpc_client:
        if (args.robot != "so101" or args.ros2 or args.shared_root or args.gamepad
                or platform.system() not in ("Linux", "Darwin")):
            parser.error("RPC services require standalone SO-101 without --ros2, --shared-root or --gamepad")
        if args.action == "install" and not (args.rpc_service_config and args.rpc_manifest):
            parser.error("--rpc-service-config and --rpc-manifest are required together")
        for field in ("rpc_service_config", "rpc_manifest", "rpc_client"):
            path = getattr(args, field)
            if path:
                setattr(args, field, path.expanduser().resolve())
    if args.gamepad:
        from recipe.common.gamepad_profile import resolve_dualsense_profile

        if args.ros2 or args.shared_root or (not multiple and args.robot not in ROBOTS):
            parser.error("--gamepad requires a standalone arm without --shared-root or --ros2")
        try:
            resolve_dualsense_profile(ROOT)
        except ValueError as exc:
            parser.error(str(exc))
    if multiple:
        if args.work_dir or args.inherit_env or args.clean:
            parser.error("--all/--list require separate managed directories without --clean")
        if args.list and any((args.check, args.doctor, args.dry_run, args.force, args.update)):
            parser.error("--list cannot be combined with another installation mode")
        if args.sensors:
            parser.error("--sensors requires an individual --robot selection")
        return args
    if args.sensors:
        if (args.robot not in ("so101", "iiwa14") or args.ros2 or args.gamepad or args.shared_root
                or getattr(args, "rpc_service_config", None)
                or platform.system() not in ("Linux", "Darwin")):
            parser.error("--sensors requires standalone SO-101 or iiwa 14 on Ubuntu or macOS")
        if args.action == "install" and args.environment == "no":
            parser.error("--sensors requires --environment yes")
    if args.robot not in robots_for(args):
        parser.error(f"{args.robot} requires standalone Ubuntu or macOS without --shared-root or --ros2")
    if args.action == "install":
        return install_options(args, args.robot)
    return args


def supports_foundation_python():
    return sys.implementation.name == "cpython" and sys.version_info[:2] >= (3, 12)


def missing_python_build_requirements():
    missing = []
    if not all(importlib.util.find_spec(module) for module in ("venv", "ensurepip")):
        missing.append("venv")
    if not (Path(sysconfig.get_path("include")) / "Python.h").is_file():
        missing.append("dev")
    return missing


def check_host():
    system = platform.system()
    mac = system == "Darwin"
    if system not in ("Linux", "Darwin") or not supports_foundation_python():
        raise RuntimeError("Use Ubuntu or macOS (Apple Silicon) with CPython 3.12 or later.")
    if mac and platform.machine() != "arm64":
        raise RuntimeError("Use native arm64 Python on Apple Silicon (disable Rosetta).")
    missing = {cmd for cmd in ("git", "ruby", "cmake") if not shutil.which(cmd)}
    build_tools = ("cc", "c++", "make", "otool") if mac else ("cc", "c++", "make")
    if any(not shutil.which(cmd) for cmd in build_tools):
        if mac:
            raise RuntimeError("Check Xcode Command Line Tools with xcode-select --install.")
        missing.add("build-essential")
    if not mac and not shutil.which("readelf"):
        missing.add("binutils")
    if "cmake" not in missing:
        version = subprocess.check_output(["cmake", "--version"], text=True).split()[2]
        if tuple(map(int, version.split(".")[:2])) < (3, 26):
            raise RuntimeError(f"CMake >= 3.26 required for Foundation's abi3 build (found {version}).")
    major, minor = sys.version_info[:2]
    python_package = f"python{major}.{minor}"
    brew_python = f"python@{major}.{minor}"
    missing.update(
        brew_python if mac else f"{python_package}-{requirement}"
        for requirement in missing_python_build_requirements()
    )
    if shutil.which("c++"):
        for header, package in (
            ("boost/version.hpp", "boost" if mac else "libboost-dev"),
            ("OpenGL/gl.h", "Xcode") if mac else ("GL/gl.h", "libgl1-mesa-dev"),
            ("GLFW/glfw3.h", "glfw" if mac else "libglfw3-dev"),
        ):
            probe = subprocess.run(
                ["c++", "-E", "-x", "c++", "-"],
                input=f"#include <{header}>\n",
                text=True,
                capture_output=True,
            )
            if probe.returncode:
                missing.add(package)
    if "Xcode" in missing:
        raise RuntimeError(
            "Check the macOS SDK and Xcode Command Line Tools (xcode-select --install)."
        )
    if missing:
        install = "brew install" if mac else "sudo apt install"
        raise RuntimeError(
            f"Missing host prerequisites. Run {install} " + " ".join(sorted(missing))
        )
    print("[OK] host prerequisites:", platform.platform(), platform.machine())


def installer_environment(inherit):
    env = os.environ.copy()
    if not inherit:
        ignored = sorted(k for k in env if k.startswith(("HAKONIWA_", "HAKO_")))
        for name in ignored:
            del env[name]
        if ignored:
            print(
                f"Ignoring {', '.join(ignored)}. Use --work-dir or --inherit-env to opt in.",
                file=sys.stderr,
            )
    return env


def checkout_revision(path):
    """Return a reproducible revision or explain why the checkout cannot be reused."""
    if not (path / ".git").exists():
        return "not a Git checkout"

    def git(*args):
        return subprocess.check_output(["git", "-C", path, *args], text=True).strip()

    try:
        head = git("rev-parse", "--verify", "--quiet", "HEAD")
    except subprocess.CalledProcessError:
        return "no valid HEAD"
    if git("status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none"):
        return f"{head} (local changes)"
    if (path / ".gitmodules").is_file():
        status = subprocess.check_output(
            ["git", "-C", path, "submodule", "status", "--recursive"], text=True
        )
        if any(line.startswith(("-", "+", "U")) for line in status.splitlines()):
            return f"{head} (submodules do not match)"
    return head


class Installer:
    def __init__(self, args, *, generation=None):
        self.args = args
        self.sources = {}
        self.composer = ROOT.parent / COMPOSER
        base = {"jazzy": "work-ros2", "humble": "work-ros2-humble"}.get(args.ros2, "work-standalone")
        if args.gamepad:
            base = "work-gamepad"
        self.env = installer_environment(args.inherit_env)
        self.env.pop("HAKO_ARM_SHARED_BUILD", None)
        work = args.work_dir or self.env.get("HAKONIWA_WORK_DIR") or ROOT.parent / base / args.robot
        self.base = Path(work).expanduser().resolve()
        self.shared = args.shared_root.expanduser().resolve() if args.shared_root else None
        if self.shared:
            if args.ros2 or args.inherit_env or args.work_dir:
                raise ValueError("--shared-root requires standalone POSIX or Windows without work/env overrides")
            self.base = self.shared / "robots" / args.robot
            if self.base.resolve() != self.base:
                raise ValueError(f"Redirected robot directory: {self.base}")
        self.pointer = self.base / "active-install.json"
        self.work = self.base
        if args.ros2:
            # The same relative link selects the CLI workspace and the shell profiles.
            self.pointer = self.base / "active-profiles"
            if self.pointer.is_symlink():
                link = self.pointer.readlink().as_posix()
                if link != "profiles":
                    match = re.fullmatch(r"generations/([0-9a-f]{24})/profiles", link)
                    if not match:
                        raise ValueError(f"Invalid ROS profile link: {self.pointer}")
                    if generation is None:
                        generation = match.group(1)
            elif self.pointer.exists():
                raise ValueError(f"Unexpected ROS profile path: {self.pointer}")
        elif generation is None and self.pointer.is_file():
            generation = json.loads(self.pointer.read_text())["generation"]
        if self.shared and generation is None:
            from shared_install import group

            generation = group(ROOT, self.env)
        if generation is not None:
            if not isinstance(generation, str) or not re.fullmatch("[0-9a-f]{24}", generation):
                raise ValueError(f"Invalid generation in {self.pointer}")
            parent = self.shared / "common" if self.shared else self.base / "generations"
            self.work = parent / generation
            if self.work.resolve() != self.work:
                raise ValueError(f"Redirected generation directory: {self.work}")
        if args.ros2 and (self.work / "profiles").resolve() != self.work / "profiles":
            raise ValueError(f"Redirected ROS profiles: {self.work}")
        self.windows = platform.system() == "Windows"
        executable = "Scripts/python.exe" if self.windows else "bin/python"
        self.python = self.work / "foundation/install/python" / executable
        self.vcpkg = None
        records = self.base / self.work.name if self.shared else self.work
        if self.shared and records.resolve() != records:
            raise ValueError(f"Redirected install records: {records}")
        self.report = records / "standalone-versions.json"
        self.ros_work_identity = self.work / "ros-install.json"
        self.cli = ROOT / "tools/recipe" / f"{args.robot}.py"
        directory = ROOT / "recipes" / args.robot
        self.runtime = directory / f"{args.robot}-joint-trajectory-control.yaml"
        self.forge = directory / f"{args.robot}-model-forge.yaml"
        self.env.update(
            HAKONIWA_WORK_DIR=str(self.work),
            PYTHONUNBUFFERED="1",
            HAKO_ARM_CHECK_JOINT_LIMITS="1",
        )
        for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
            self.env.pop(name, None)
        if self.windows:
            self.env["PYTHONUTF8"] = "1"
        if args.non_interactive:
            self.env.update(GIT_TERMINAL_PROMPT="0", PIP_NO_INPUT="1")
        self.stage = "setup"
        self.ros = None
        if args.ros2:
            from install_ros2 import RosInstaller

            ws = self.env.get("HAKONIWA_ROS2_WS") or self.work / "ros2"
            if generation and Path(ws).expanduser().resolve() != self.work / "ros2":
                raise ValueError("Unset HAKONIWA_ROS2_WS to use the generation-owned ROS workspace.")
            self.ros = RosInstaller(self, ROOT, Path(ws).expanduser().resolve())

    def run(self, *cmd, capture=False, cwd=None):
        print("+", shlex.join(map(str, cmd)), flush=True)
        return subprocess.run(
            cmd,
            check=True,
            text=True,
            env=self.env,
            cwd=cwd,
            stdin=subprocess.DEVNULL if self.args.non_interactive else None,
            stdout=subprocess.PIPE if capture else None,
        ).stdout

    @property
    def workspace(self):
        return self.composer / "tools/workspace.py"

    @property
    def recipe(self):
        return self.composer / "tools/recipe.py"

    def clone(self, target, url, revision):
        # Publish only a complete checkout. Submodules follow the pinned tree.
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            checkout = Path(tmp) / "checkout"
            self.run("git", "clone", "--no-checkout", "--", url, checkout)
            self.run("git", "-C", checkout, "checkout", "--detach", revision)
            self.run("git", "-C", checkout, "submodule", "update", "--init", "--recursive")
            checkout.rename(target)

    def mismatch(self, name, expected, actual):
        raise RuntimeError(
            f"{self.args.robot}: {name}: expected {expected}, got {actual}. "
            "Check your overrides or use a fresh HAKONIWA_WORK_DIR."
        )

    def select_root(self, name, override, expected):
        configured = self.env.get(override)
        if name == COMPOSER and not configured:
            override = "HAKONIWA_BUSINESS_PACK_ROOT"
            configured = self.env.get(override)
        if configured:
            path = Path(configured).expanduser().resolve()
            actual = checkout_revision(path) if path.exists() else "missing checkout"
            if actual != expected[name]:
                self.mismatch(name, expected[name], f"{actual} at {override}={path}")
            return path
        isolated = self.work / "sources" / self.args.robot / name
        if self.shared:
            isolated = self.work / "sources" / name
        if isolated.exists():
            return isolated
        for repo, pin in expected.items():
            sibling = ROOT.parent / repo
            if not sibling.exists():
                continue
            actual = checkout_revision(sibling)
            if actual != pin:
                print(
                    f"{self.args.robot}: {repo}: expected {pin}, got {actual} at {sibling}. "
                    f"Keeping it unchanged. Selecting {isolated} for {name}."
                )
                return isolated
        return ROOT.parent / name

    def validate_pin(self, name, pin):
        if not isinstance(pin, str) or not re.fullmatch("[0-9a-f]{40}", pin):
            self.mismatch(name, "a full commit SHA", pin)

    def checkout(self, name, path, url, pin):
        self.validate_pin(name, pin)
        if not path.exists() and self.args.action == "install" and not self.args.dry_run:
            self.clone(path, url, pin)
        actual = checkout_revision(path)
        if actual != pin:
            self.mismatch(name, pin, f"{actual} at {path}")
        self.sources[name] = (path, url, pin)
        print(f"[OK] {name} {actual} ({path})")

    def update_target(self):
        """Select a separate destination before inspecting the old Foundation receipts."""
        if self.shared:
            from shared_install import group

            key = group(ROOT, installer_environment(False))
            if key == self.work.name:
                return self
            if not self.args.dry_run:
                self.ensure_stopped()
            return Installer(self.args, generation=key)
        if not self.report.is_file():
            return self
        from install_state import digest

        installed = json.loads(self.report.read_text())
        self.check_identity(installed)
        pins = json.loads((ROOT / "versions/standalone.json").read_text())
        model, = self.load_yaml(ROOT / "sources/models" / self.args.robot / "source.yaml")
        wanted = {COMPOSER: pins[COMPOSER], **pins["foundation"], **pins["recipe"],
                  RUNTIME: pins["runtime"]["revision"]}
        if self.ros:
            wanted.update({f"ros2/{name}": pin for name, pin in self.ros.revisions().items()})
        actual = {name: spec["revision"] for name, spec in installed["repositories"].items()}
        # Adding/removing sensors changes the build inputs. Only a pin change
        # on an already-installed adapter requires a new generation.
        if self.args.sensors and SENSOR_ADAPTER in actual:
            wanted[SENSOR_ADAPTER] = pins["sensors"]["revision"]
        else:
            actual.pop(SENSOR_ADAPTER, None)
        source = {"url": model["repo"], "revision": model["revision"]}
        changes = [name for name in sorted(actual.keys() | wanted.keys())
                   if actual.get(name) != wanted.get(name)]
        if source != installed["model_source"]:
            changes.append("model")
        if not changes:
            return self
        identity = [self.args.robot, pins, source]
        if self.ros:
            if self.ros.workspace != self.work / "ros2":
                raise ValueError("Unset HAKONIWA_ROS2_WS before updating. External workspace preserved.")
            identity.extend([self.args.ros2, self.ros.revisions()])
        key = digest(identity)[:24]
        target = Installer(self.args, generation=key)
        if target.work == self.work:
            raise RuntimeError(f"Inconsistent version report: {self.report}")
        print(f"[UPDATE] {', '.join(changes)} -> {target.work}")
        if not self.args.dry_run:
            self.ensure_stopped()
        return target

    def activate(self, target):
        if self.ros:
            from recipe.ros2_smoke import validate_install

            self.ensure_stopped()
            target.check_identity_file(target.report)
            validate_install(target.ros, require_headless=False)
            profiles = target.work / "profiles"
            for role in ("bridge", "monitor", "control"):
                script = profiles / f"activate-host-ros-{role}.bash"
                if not script.is_file() or script.resolve() != script:
                    raise RuntimeError(f"Missing or redirected profile: {script}")
            with tempfile.TemporaryDirectory(dir=self.base) as tmp:
                link = Path(tmp) / self.pointer.name
                link.symlink_to(profiles.relative_to(self.base), target_is_directory=True)
                link.replace(self.pointer)
            print(f"[ACTIVE] {target.work}")
            return
        if target is self and not self.shared:
            return
        self.ensure_stopped()
        target.check_identity_file(target.report)
        with tempfile.TemporaryDirectory(dir=self.base) as tmp:
            marker = Path(tmp) / self.pointer.name
            marker.write_text(json.dumps({"generation": target.work.name}) + "\n")
            marker.replace(self.pointer)
        print(f"[ACTIVE] {target.work}")

    def prepare_sources(self):
        self.stage = "Dependency selection"
        pins = json.loads((ROOT / "versions/standalone.json").read_text())
        model_path = ROOT / "sources/models" / self.args.robot / "source.yaml"
        # Bootstrap from the arm's own Recipe before its exporter is available.
        model, runtime = self.load_yaml(model_path, self.runtime)
        composer = runtime["recipe_local_requirements"][COMPOSER]
        self.validate_pin("model", model.get("revision"))
        self.model = {"url": model["repo"], "revision": model["revision"]}
        requested = runtime["foundation_requirements"]
        if set(requested) != set(pins["foundation"]):
            self.mismatch("Foundation components", sorted(pins["foundation"]), sorted(requested))
        for name, revision in pins["foundation"].items():
            actual = requested[name].get("source", {}).get("revision")
            if actual != revision:
                self.mismatch(name, revision, actual)
        self.prepare_foundation(pins, composer)
        self.prepare_recipes({COMPOSER: pins[COMPOSER], **pins["recipe"]}, pins["runtime"])
        if self.args.sensors:
            pin = pins["sensors"]["revision"]
            override = "HAKO_ROBOT_ARM_SENSOR_ADAPTER_ROOT"
            path = self.select_root(SENSOR_ADAPTER, override, {SENSOR_ADAPTER: pin})
            self.checkout(SENSOR_ADAPTER, path, pins["sensors"]["url"], pin)
            # Only the manual Recipe can opt in to third-party sensor libraries.
            self.env[override] = str(path)
            self.env["HAKO_ROBOT_ARM_SENSOR_IMPLEMENTATIONS"] = "reference"
            self.env["HAKO_ROBOT_ARM_SENSOR_LIBRARIES"] = ""
            self.env["HAKO_ROBOT_ARM_SENSOR_HOST_MODELS"] = ""
        if self.ros:
            self.ros.prepare_sources()
        if self.report.is_file():
            self.check_identity_file(self.report)
            self.check_previous_install()
        elif self.args.action != "install":
            raise RuntimeError(
                f"Missing {self.report}. Run {INSTALL} --robot {self.args.robot} --headless first."
            )

    def prepare_foundation(self, pins, composer):
        self.foundation = pins["foundation"]
        self.check_receipts(required=self.args.action != "install")
        override = composer["root"]["override_env"]
        self.composer = self.select_root(COMPOSER, override, {COMPOSER: pins[COMPOSER]})
        self.env[override] = str(self.composer)
        self.checkout(COMPOSER, self.composer, composer["source"]["url"], pins[COMPOSER])

        key = "HAKONIWA_FOUNDATION_SOURCE_ROOT"
        root = self.composer.parent
        if key in self.env:
            root = Path(self.env[key])
            if not root.is_absolute() or not root.is_dir():
                raise RuntimeError(f"{key} must be an existing absolute directory")
            root = root.resolve()
        else:
            isolated = self.work / "sources" / self.args.robot
            if any((isolated / name).exists() or
                   ((root / name).exists() and checkout_revision(root / name) != pin)
                   for name, pin in self.foundation.items()):
                root = isolated
        self.env[key] = str(root)
        catalog = json.loads((self.composer / "catalog/foundation-components.json").read_text())
        for name, pin in self.foundation.items():
            component = catalog["components"][name]
            path = root / name
            if (Path(component["source"]) != Path("..") / name or
                    path.is_symlink() or path.resolve() != path):
                raise RuntimeError(f"Unexpected Foundation source for {name} at {path}")
            self.checkout(name, path, component["repository"], pin)

    def prepare_recipes(self, shared, runtime):
        # Verify the manual recipes against the common installer source.
        for recipe in (self.runtime, self.forge):
            data = json.loads(
                self.run(
                    "ruby",
                    self.composer / "recipes/tools/export_recipe_json.rb",
                    recipe,
                    capture=True,
                )
            )
            for name, spec in data["recipe_local_requirements"].items():
                source = spec["source"]
                if name == RUNTIME:
                    if source["url"] != runtime["url"]:
                        self.mismatch(name, runtime["url"], source["url"])
                    pin = runtime["revision"]
                else:
                    pin = shared.get(name)
                self.validate_pin(name, pin)
                if source.get("revision") not in (None, "main", pin):
                    self.mismatch(name, pin, source["revision"])
                if name in self.sources:
                    if self.sources[name][1:] != (source["url"], pin):
                        self.mismatch(name, self.sources[name][1:], (source["url"], pin))
                    continue
                override = spec["root"]["override_env"]
                path = self.select_root(name, override, {name: pin})
                self.checkout(name, path, source["url"], pin)
                self.env[override] = str(path)

    def check_previous_install(self):
        # Only FR5 retains its inputs on reinstall. Tests and controls never run Forge.
        if self.args.action == "install" and self.args.robot != "fr5":
            return
        installed = json.loads(self.report.read_text())
        if self.args.action != "install":
            self.check_identity(installed)
        if installed.get("model_source") != self.model:
            self.mismatch("model source", self.model, installed.get("model_source"))
        if self.args.action == "install":
            return
        # A different checkout may now match the Recipe while the binary
        # still belongs to an earlier installation.
        for name, (_, url, pin) in self.sources.items():
            expected = {"url": url, "revision": pin}
            actual = installed["repositories"].get(name)
            if actual != expected:
                self.mismatch(f"{name} (installed)", expected, actual)

    def check_identity_file(self, path):
        self.check_identity(json.loads(path.read_text()), path=path)

    def check_identity(self, installed, *, path=None):
        if not isinstance(installed, dict):
            raise ValueError(f"Invalid installation identity: {path or self.report}")
        if self.args.action != "install" and installed.get("gamepad", False) != self.args.gamepad:
            raise RuntimeError("Launcher mode mismatch. Match --gamepad and --work-dir to the installation.")
        if self.args.action == "test" or (self.args.action == "run" and self.args.operation == "start"):
            from install_state import files

            config = self.args.rpc_service_config
            if installed.get("rpc_service_config") != (str(config) if config else None):
                raise RuntimeError("Match --rpc-service-config to the installation. RPC replaces the motion demo.")
            if config and (not config.is_file() or installed.get("rpc_digest") != files(config)):
                raise RuntimeError("RPC definition changed. Reinstall with --rpc-service-config and --rpc-manifest.")
        if installed.get("ros2") and not self.ros:
            raise RuntimeError(
                f"Select a standalone HAKONIWA_WORK_DIR or specify --ros2 {installed['ros2']}."
            )
        if self.args.action != "install" and installed.get("sensors", False) != self.args.sensors:
            raise RuntimeError("Sensor mode mismatch. Match --sensors and --work-dir to the installation.")
        if installed.get("robot") != self.args.robot:
            self.mismatch("installed robot", self.args.robot, installed.get("robot"))
        if installed.get("ros2") != self.args.ros2:
            self.mismatch("ROS 2", self.args.ros2, installed.get("ros2"))

    def validate_launcher(self):
        if self.ros or self.args.robot == "excavator":
            return
        path = self.session.parents[1] / "config/launcher.json"
        if self.args.rpc_service_config:
            assets = json.loads(path.read_text())["assets"]
            plant = assets[0]["args"]
            if (assets[0]["name"] != "so101-plant" or "--rpc-service-config" not in plant
                    or plant[plant.index("--rpc-service-config") + 1:][:1] != [str(self.args.rpc_service_config)]
                    or any(item["name"] != "so101-rpc-client" for item in assets[1:])):
                raise RuntimeError("Unexpected RPC launcher. Reinstall with the intended --rpc-service-config.")
            return
        if not self.args.gamepad and not path.is_file():
            if self.args.sensors:
                raise RuntimeError("Missing sensor launcher. Reinstall with --sensors.")
            return
        assets = json.loads(path.read_text())["assets"]
        robot = self.args.robot
        names = [item["name"] for item in assets]
        if self.args.sensors:
            manifest = str(path.parent / "asset-manifest-sensors.json")
            if not any(item["name"] == f"{robot}-plant" and item["args"][:2] == ["--manifest", manifest]
                       for item in assets):
                raise RuntimeError("Expected a sensor launcher. Reinstall with --sensors.")
        role = "gamepad-controller" if self.args.gamepad else "trajectory-sender"
        if sorted(names) != sorted([f"{robot}-plant", f"{robot}-{role}"]):
            raise RuntimeError("Unexpected launcher. Reinstall with the intended --gamepad setting.")
        if not self.args.gamepad:
            return
        from recipe.common.gamepad_profile import resolve_dualsense_profile

        sender = assets[names.index(f"{robot}-{role}")]
        plant = assets[names.index(f"{robot}-plant")]
        profile, _ = resolve_dualsense_profile(ROOT)
        args = plant["args"]
        if (args[:1] != ["--manifest"] or len(args) < 2
                or args[1] not in [str(path.parent / name) for name in
                                   ("asset-manifest.json", "asset-manifest-environment.json")]
                or sender["args"] != [str(ROOT / "tools/control/arm_manual.py"), args[1],
                                      "--device-profile", str(profile)]
                or sender["command"] != str(self.python)):
            raise RuntimeError("Incorrect DualSense launcher or profile. Reinstall with --gamepad.")
        if self.args.action == "test" and "--no-viewer" not in args:
            raise RuntimeError("Reinstall with --gamepad --headless before testing.")
        if self.args.action == "run":
            self.inside("Check DualSense", *sender["args"], "--check-device")

    def control(self):
        operation = self.args.operation
        if not self.python.is_file() or not self.report.is_file():
            ros = f" --ros2 {self.args.ros2}" if self.args.ros2 else ""
            raise RuntimeError(
                f"No installation in {self.work}. Run {INSTALL} --robot {self.args.robot}{ros} first."
            )
        if operation == "start":
            self.prepare_sources()
            self.validate_launcher()
            if self.ros:
                from recipe.ros2_smoke import validate_install

                self.stage = "Check virtual ROS 2 configuration"
                validate_install(self.ros, require_headless=False)
            self.inside("Arm doctor", self.cli, "doctor")
            self.inside("Start simulator", self.cli, "start")
            return

        # Allow stopping a session even if a checkout or pin changed since start.
        # Use only the installed launcher and its own work directory.
        self.stage = f"Simulator {operation}"
        self.check_identity_file(self.report)
        self.session_command("terminate" if operation == "stop" else "status")

    @property
    def session(self):
        return self.work / "recipes" / self.runtime.stem / "runtime/launcher-session.json"

    def session_command(self, operation, *, capture=False):
        if not self.session.is_file():
            raise RuntimeError(f"No launcher session for {self.args.robot} in {self.work}.")
        return self.run(
            self.python, "-I", "-B", "-m", "hakoniwa_pdu.apps.launcher.hako_launcher_ctl",
            operation, self.session, capture=capture,
        )

    def ensure_stopped(self):
        if self.session.exists():
            output = self.session_command("status", capture=True)
            lines = output.strip().splitlines()
            status = json.loads(lines[-1]) if lines else None
            if not isinstance(status, dict) or status.get("state") != "TERMINATED":
                raise RuntimeError(f"Stop {self.args.robot} before modifying {self.work}.")

    def clean_build(self):
        self.stage = "Clean robot build"
        build = self.work / "recipes" / self.runtime.stem / "build"
        if build.resolve() != build or build.is_symlink():
            raise RuntimeError(f"Refusing redirected build directory: {build}")
        if not build.exists():
            return
        self.check_identity_file(self.report)
        self.ensure_stopped()
        if not (build / "CMakeCache.txt").is_file():
            raise RuntimeError(f"Unrecognized CMake build directory: {build}")
        print(f"[CLEAN] {build}")
        shutil.rmtree(build)

    def doctor(self):
        print(f"Robot: {self.args.robot}\nWork: {self.work}")
        self.check_identity_file(self.report)
        if not self.python.is_file():
            raise RuntimeError(f"Missing Foundation Python: {self.python}")
        self.prepare_sources()
        self.verify_mujoco()
        if self.ros:
            from recipe.ros2_smoke import validate_install

            validate_install(self.ros, require_headless=False)
        self.inside("Arm doctor", self.cli, "doctor")
        print(f"[OK] {self.args.robot} in {self.work}")

    def load_yaml(self, *paths):
        return json.loads(
            self.run(
                "ruby",
                "-ryaml",
                "-rjson",
                "-rdate",
                "-e",
                "puts JSON.generate(ARGV.map { |p| YAML.safe_load_file(p, permitted_classes: [Date]) })",
                *paths,
                capture=True,
            )
        )

    def check_receipts(self, *, required):
        # A previously installed Foundation may satisfy the feature checks
        # even when its binaries were built from a different commit.
        directory = self.work / "foundation/install/share/hakoniwa/receipts"
        paths = {name: directory / f"{name}.yaml" for name in self.foundation}
        available = [path for path in paths.values() if path.is_file()]
        if required:
            for name, path in paths.items():
                if not path.is_file():
                    self.mismatch(name, self.foundation[name], f"missing receipt {path}")
        if not available:
            return
        for path, data in zip(available, self.load_yaml(*available), strict=True):
            receipt = data["component"]
            name = path.stem
            if receipt["id"] != name:
                self.mismatch(path, name, receipt["id"])
            actual = receipt.get("source_revision")
            if actual != self.foundation[name]:
                self.mismatch(f"{name} (installed)", self.foundation[name], actual)

    def verify_mujoco(self):
        mujoco_root = self.sources["hakoniwa-mujoco-robots"][0]
        mujoco = (mujoco_root / "MUJOCO_VERSION.txt").read_text().strip()
        target = (
            "robot-arm-dobot-asset" if self.ros and self.ros.dobot else "robot-arm-hakoniwa-asset"
        )
        if self.args.robot == "excavator":
            target = "robot-excavator-hakoniwa-asset"
        binary = self.work / "recipes" / self.runtime.stem / "build/bin" / target
        if self.windows:
            import standalone_windows

            actual = standalone_windows.mujoco_version(binary.with_suffix(".exe"), self.run)
        else:
            if platform.system() == "Darwin":
                dynamic = self.run("otool", "-L", binary, capture=True)
                linked = re.search(r"(?:/|\s)libmujoco\.([0-9.]+)\.dylib\s", dynamic)
            else:
                dynamic = self.run("readelf", "-d", binary, capture=True)
                linked = re.search(r"\[libmujoco\.so\.([^\]]+)\]", dynamic)
            actual = linked.group(1) if linked else "no versioned libmujoco"
        if actual != mujoco:
            self.mismatch("linked MuJoCo", mujoco, actual)
        if self.args.robot == "excavator":
            # The separate calibration venv does not supply the runtime library.
            return mujoco
        requirements = (self.forge.parent / "model-forge-requirements.txt").read_text()
        package = re.search(r"^(mujoco(?:-core)?)==", requirements, re.MULTILINE)
        if package:
            installed = self.run(
                self.python,
                "-c",
                f"from importlib.metadata import version; print(version('{package.group(1)}'))",
                capture=True,
            ).strip()
            if installed != mujoco:
                self.mismatch("Python MuJoCo", mujoco, installed)
        return mujoco

    def record_versions(self):
        self.stage = "Verify installed versions"
        self.check_receipts(required=True)
        repositories = {}
        for name, (path, url, expected) in self.sources.items():
            actual = checkout_revision(path)
            if actual != expected:
                self.mismatch(name, expected, f"{actual} at {path}")
            repositories[name] = {"url": url, "revision": actual}
        mujoco = self.verify_mujoco()
        result = {
            "robot": self.args.robot,
            "robot_arm": self.run("git", "-C", ROOT, "rev-parse", "HEAD", capture=True).strip(),
            "mujoco": mujoco,
            "model_source": self.model,
            "repositories": repositories,
        }
        if self.args.sensors:
            result["sensors"] = True
        if self.args.gamepad:
            result["gamepad"] = True
        if self.args.rpc_service_config:
            from install_state import files

            result["rpc_service_config"] = str(self.args.rpc_service_config)
            result["rpc_digest"] = files(self.args.rpc_service_config)
        if self.ros:
            result["ros2"] = self.args.ros2
        self.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(f"[OK] MuJoCo {mujoco}, revisions: {self.report}")

    def inside(self, stage, *command, bootstrap=False):
        self.stage = stage
        print(f"\n== {stage} ==", flush=True)
        interpreter = sys.executable if bootstrap else self.python
        self.run(sys.executable, self.workspace, "run", "--", interpreter, *command)

    def install(self):
        print(f"Robot: {self.args.robot}\nComposer: {self.composer}\nWork: {self.work}")
        if self.vcpkg:
            import standalone_windows

            self.env["CMAKE_GENERATOR"] = standalone_windows.toolchain()[0]
        from install_state import Plan

        plan = Plan(ROOT, self)
        if self.ros:
            print("[BUILD] ROS 2 (host overlays are always refreshed)")
        if self.args.dry_run:
            return
        if plan.steps or self.ros:
            self.ensure_stopped()
        if plan.path.is_file():
            plan.path.unlink()
        if self.args.clean:
            self.clean_build()
        if self.vcpkg and "foundation" in plan.steps:
            self.stage = "Register Windows Foundation toolchain"
            self.run(
                sys.executable,
                self.composer / "tools/foundation.py",
                "toolchain",
                "--recipe-id",
                self.runtime.stem,
                "--vcpkg-root",
                self.vcpkg,
            )
        if "foundation" in plan.steps:
            for action in ("plan", "configure"):
                self.inside(
                    f"Runtime {action}", self.recipe, action, "--recipe", self.runtime, bootstrap=True
                )
        self.inside("Workspace doctor", self.workspace, "doctor")
        self.inside("Runtime doctor", self.recipe, "doctor", "--recipe", self.runtime)
        if "forge" in plan.steps:
            for action in ("plan", "configure"):
                self.inside(f"Model Forge {action}", self.recipe, action, "--recipe", self.forge)
            if self.args.robot == "excavator":
                self.inside("Excavator tools", ROOT / "tools/install_excavator_bucket_proxy_tools.py",
                            bootstrap=True)
            self.inside("Forge model", self.cli, "forge")
        mode = ["--headless"] if self.args.headless else []
        if self.args.sensors:
            mode.append("--sensors")
        if "configure" in plan.steps:
            self.inside(
                "Configure launcher",
                self.cli,
                "configure",
                *mode,
                *(["--environment"] if self.args.environment == "yes" else []),
                *(["--ros2-tcp"] if self.ros else []),
                *(["--gamepad"] if self.args.gamepad else []),
                *(["--rpc-service-config", self.args.rpc_service_config, "--rpc-manifest", self.args.rpc_manifest]
                  if self.args.rpc_service_config else []),
                *(["--rpc-client", self.args.rpc_client] if self.args.rpc_client else []),
                "--realtime-sync-cycle-msec",
                "2" if self.args.rpc_service_config else "50",
            )
        native = None
        if self.shared:
            from shared_install import NativeRuntime

            native = NativeRuntime(ROOT, self)
            if not self.args.force and native.reusable():
                print(f"[REUSE] Runtime {native.directory}")
            else:
                self.env["HAKO_ARM_SHARED_BUILD"] = native.key
                try:
                    self.inside("Build runtime", self.cli, "build", *mode)
                finally:
                    del self.env["HAKO_ARM_SHARED_BUILD"]
            native.link_asset()
        elif "runtime" in plan.steps:
            self.inside("Build runtime", self.cli, "build", *mode,
                        *(["--controller-plugin"] if self.args.rpc_service_config else []))
        if self.ros:
            self.ros.build()
        self.inside("Arm doctor", self.cli, "doctor")
        self.record_versions()
        if self.report.is_file():
            plan.publish(ROOT, self)
            if native:
                native.publish()
                from shared_cleanup import register

                register(self, native, forged="forge" in plan.steps)
        print(f"[OK] Installed {self.args.robot} in {self.work}")


def list_installation(args):
    try:
        inst = Installer(args)
        status = "missing"
        if inst.report.is_file():
            inst.check_identity_file(inst.report)
            status = "recorded" if inst.python.is_file() else "incomplete"
        print(f"{args.robot:<9} {status:<12} {inst.report.parent}")
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        print(f"{args.robot:<9} invalid      {exc}")


def main(argv=None):
    args = arguments(argv)
    if getattr(args, "cleanup", None):
        from shared_cleanup import cleanup

        def ensure_stopped(robot, generation):
            selected = argparse.Namespace(**{**vars(args), "robot": robot})
            Installer(selected, generation=generation).ensure_stopped()

        try:
            cleanup(args, ROBOTS, ensure_stopped)
            return 0
        except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
            print(f"error: cleanup: {exc}", file=sys.stderr)
            return 1
    if args.action == "install" and (args.list or args.all):
        for robot in robots_for(args):
            selected = install_options(args, robot)
            if args.list:
                list_installation(selected)
            elif run_one(selected):
                return 1
        return 0
    return run_one(args)


def run_one(args):
    changing = ((args.action == "install" and not (args.check or args.dry_run))
                or args.action == "test" or getattr(args, "operation", None) == "start")
    if args.ros2 and changing and sys.platform == "linux":
        # A concurrent start must not choose the old generation during activation.
        import fcntl
        try:
            initial = Installer(args)
            base = initial.base
            if args.action == "install" and not base.exists():
                check_host()
                initial.ros.check_host()
                base.mkdir(parents=True, exist_ok=True)
            if not base.is_dir():
                return execute(args)
            fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return execute(args)
            finally:
                os.close(fd)
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            print(f"error: ROS workspace: {exc}", file=sys.stderr)
            return 1
    if args.shared_root and changing:
        try:
            from shared_install import exclusive

            inst = Installer(args)
            if getattr(args, "clean", False):
                raise ValueError("--clean cannot remove shared builds. Use --force.")
            with exclusive(inst.shared):
                for robot in ROBOTS:
                    other = Installer(argparse.Namespace(**{**vars(args), "robot": robot}))
                    other.ensure_stopped()
                return execute(args)
        except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    return execute(args)


def execute(args):
    installer = None
    try:
        installer = Installer(args)
        if args.action == "run":
            installer.control()
        elif args.action == "doctor":
            installer.doctor()
        elif args.action == "test":
            if not installer.python.is_file():
                ros = f" --ros2 {args.ros2}" if args.ros2 else ""
                raise RuntimeError(f"Run {INSTALL} --robot {args.robot}{ros} --headless first.")
            if installer.ros:
                installer.ros.check_host()
            installer.prepare_sources()
            installer.validate_launcher()
            installer.inside("Arm doctor", installer.cli, "doctor")
            if installer.ros:
                from recipe.ros2_smoke import smoke

                installer.stage = "Isolated ROS 2 smoke test"
                smoke(installer.ros)
            else:
                installer.inside("Motion smoke test", installer.cli, "smoke",
                                 "--gamepad" if args.gamepad else "--verify-motion")
        else:
            active = installer
            if not args.check:
                installer = active.update_target()
            if installer.windows:
                import standalone_windows

                installer.vcpkg = standalone_windows.check_host(installer.work)
            else:
                check_host()
            if installer.ros:
                installer.ros.check_host()
            elif installer.ros_work_identity.exists():
                installer.check_identity_file(installer.ros_work_identity)
            if not args.check:
                if args.dry_run and not installer.report.is_file():
                    print("[BUILD] all stages (no verified installation)")
                    return 0
                if installer.ros and not args.dry_run:
                    installer.ros.reserve_work_dir()
                if installer.shared and not args.dry_run:
                    from shared_install import prepare

                    prepare(installer)
                installer.prepare_sources()
                installer.install()
                if not args.dry_run:
                    active.activate(installer)
    except (OSError, KeyError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        stage = installer.stage if installer else "setup"
        print(f"error: {stage}: {exc}", file=sys.stderr)
        if args.action == "run" and stage == "Start simulator":
            ros = f" --ros2 {args.ros2}" if args.ros2 else ""
            print(f"Check the session with {RUN} --robot {args.robot}{ros} status.", file=sys.stderr)
        elif not args.check:
            print("Correct the error above and rerun the same command.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # The entry points use isolated Python (-I). Only trust our own tools.
    sys.path.insert(0, str(ROOT / "tools"))
    raise SystemExit(main())
