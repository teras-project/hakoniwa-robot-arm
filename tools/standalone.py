#!/usr/bin/env python3
"""Provision a standalone arm using the Business Pack Workspace and Recipes."""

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
ROBOTS = ("nova5", "fr5", "so101")
COMPOSER_URL = "https://github.com/hakoniwalab/hakoniwa-business-pack.git"
RUNTIME = "hakoniwa-robot-runtime"


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    install = commands.add_parser("install", prog="./install.sh", help="install a standalone arm")
    test = commands.add_parser("test", prog="./test.sh", help="check an installed standalone arm")
    test.add_argument(
        "--smoke", action="store_true", required=True, help="check headless motion and shutdown"
    )
    test.set_defaults(non_interactive=True, check=False)
    for command in (install, test):
        command.add_argument("--robot", choices=ROBOTS, default="nova5", help="default: nova5")
    install.add_argument("--check", action="store_true", help="check host tools only (offline)")
    install.add_argument("--headless", action="store_true", help="disable the MuJoCo viewer")
    install.add_argument(
        "--non-interactive", action="store_true", help="disable input and Git/pip prompts"
    )
    return parser.parse_args(argv)


def check_host():
    if platform.system() != "Linux" or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Use Ubuntu 24.04 with Python 3.12 for this installer.")
    missing = set()
    for command, package in (
        ("git", "git"),
        ("ruby", "ruby"),
        ("cmake", "cmake"),
        ("cc", "build-essential"),
        ("c++", "build-essential"),
        ("make", "build-essential"),
    ):
        if not shutil.which(command):
            missing.add(package)
    if "cmake" not in missing:
        version = subprocess.check_output(["cmake", "--version"], text=True).split()[2]
        if tuple(map(int, version.split(".")[:2])) < (3, 21):
            raise RuntimeError(f"CMake >= 3.21 required (found {version}).")
    if not all(importlib.util.find_spec(module) for module in ("venv", "ensurepip")):
        missing.add("python3.12-venv")
    if not (Path(sysconfig.get_path("include")) / "Python.h").is_file():
        missing.add("python3.12-dev")
    if shutil.which("c++"):
        for header, package in (
            ("boost/version.hpp", "libboost-dev"),
            ("GL/gl.h", "libgl1-mesa-dev"),
            ("GLFW/glfw3.h", "libglfw3-dev"),
        ):
            probe = subprocess.run(
                ["c++", "-E", "-x", "c++", "-"],
                input=f"#include <{header}>\n",
                text=True,
                capture_output=True,
            )
            if probe.returncode:
                missing.add(package)
    if missing:
        raise RuntimeError(
            "Missing host prerequisites. Run sudo apt install " + " ".join(sorted(missing))
        )
    print("[OK] Ubuntu host prerequisites")


def path_from_env(key, default):
    return Path(os.environ.get(key) or default).expanduser().resolve()


class Installer:
    def __init__(self, args):
        self.args = args
        self.composer = path_from_env(
            "HAKONIWA_COMPOSER",
            os.environ.get("HAKONIWA_BUSINESS_PACK_ROOT") or ROOT.parent / "hakoniwa-business-pack",
        )
        self.work = path_from_env("HAKONIWA_WORK_DIR", ROOT.parent / "work-standalone" / args.robot)
        self.python = self.work / "foundation/install/python/bin/python"
        self.workspace = self.composer / "tools/workspace.py"
        self.recipe = self.composer / "tools/recipe.py"
        self.cli = ROOT / "tools/recipe" / f"{args.robot}.py"
        directory = ROOT / "recipes" / args.robot
        self.runtime = directory / f"{args.robot}-joint-trajectory-control.yaml"
        self.forge = directory / f"{args.robot}-model-forge.yaml"
        self.env = dict(
            os.environ,
            HAKONIWA_COMPOSER=str(self.composer),
            HAKONIWA_WORK_DIR=str(self.work),
            PYTHONUNBUFFERED="1",
            HAKO_ARM_CHECK_JOINT_LIMITS="1",
        )
        for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
            self.env.pop(name, None)
        if args.non_interactive:
            self.env.update(GIT_TERMINAL_PROMPT="0", PIP_NO_INPUT="1")
        self.stage = "setup"

    def run(self, *cmd, capture=False):
        print("+", shlex.join(map(str, cmd)), flush=True)
        return subprocess.run(
            cmd,
            check=True,
            text=True,
            env=self.env,
            stdin=subprocess.DEVNULL if self.args.non_interactive else None,
            stdout=subprocess.PIPE if capture else None,
        ).stdout

    def clone(self, target, url, revision=None):
        # Only publish a complete checkout. A failed download can be retried in place.
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            checkout = Path(tmp) / "checkout"
            pinned = revision and re.fullmatch("[0-9a-f]{40}", revision)
            options = ["--branch", revision] if revision and not pinned else []
            self.run("git", "clone", *options, "--", url, checkout)
            if pinned:
                self.run("git", "-C", checkout, "checkout", "--detach", revision)
            if revision:
                self.run("git", "-C", checkout, "submodule", "update", "--init", "--recursive")
            checkout.rename(target)

    def prepare_runtime(self):
        # The Nova5 fork and the other arms' upstream use the same sibling name.
        # Composer may switch a clean sibling to a pin, or just warn for a branch.
        # Never move an existing sibling when selecting another arm.
        source = json.loads(
            self.run(
                "ruby",
                self.composer / "recipes/tools/export_recipe_json.rb",
                self.runtime,
                capture=True,
            )
        )["recipe_local_requirements"][RUNTIME]["source"]
        revision = source["revision"]
        override = "HAKONIWA_ROBOT_RUNTIME_ROOT"
        path = path_from_env(override, ROOT.parent / RUNTIME)
        if not path.exists() and not self.env.get(override):
            return  # Composer can clone the normal sibling.

        def matches(root):
            if not (root / ".git").exists():
                return False

            def git(*args):
                return self.run("git", "-C", root, *args, capture=True).strip()

            if re.fullmatch("[0-9a-f]{40}", revision):
                return git("rev-parse", "HEAD") == revision
            remote = git("remote", "get-url", "origin").replace(
                "git@github.com:", "https://github.com/"
            )
            return (
                remote.removesuffix(".git") == source["url"].removesuffix(".git")
                and git("branch", "--show-current") == revision
            )

        if not matches(path):
            if self.env.get(override):
                raise RuntimeError(
                    f"Check {override}: expected {source['url']} at {revision}, got {path}"
                )
            path = self.work / "sources" / self.args.robot / RUNTIME
            if not path.exists():
                self.clone(path, source["url"], revision)
            elif not matches(path):
                raise RuntimeError(
                    f"Runtime revision mismatch in {path}. Select a fresh HAKONIWA_WORK_DIR."
                )
        self.env[override] = str(path)

    def inside(self, stage, *command, bootstrap=False):
        self.stage = stage
        print(f"\n== {stage} ==", flush=True)
        interpreter = sys.executable if bootstrap else self.python
        self.run(sys.executable, self.workspace, "run", "--", interpreter, *command)

    def install(self):
        print(f"Robot: {self.args.robot}\nComposer: {self.composer}\nWork: {self.work}")
        self.stage = "Business Pack"
        if not self.composer.exists():
            if self.composer != ROOT.parent / "hakoniwa-business-pack":
                raise RuntimeError("Set HAKONIWA_COMPOSER to an existing Business Pack checkout.")
            self.clone(self.composer, COMPOSER_URL)
        if not self.workspace.is_file() or not self.recipe.is_file():
            raise RuntimeError(
                f"Invalid Business Pack at {self.composer}. Check HAKONIWA_COMPOSER."
            )
        self.stage = "Runtime source selection"
        self.prepare_runtime()
        for action in ("plan", "configure"):
            self.inside(
                f"Runtime {action}", self.recipe, action, "--recipe", self.runtime, bootstrap=True
            )
        self.inside("Workspace doctor", self.workspace, "doctor")
        self.inside("Runtime doctor", self.recipe, "doctor", "--recipe", self.runtime)
        for action in ("plan", "configure"):
            self.inside(f"Model Forge {action}", self.recipe, action, "--recipe", self.forge)
        self.inside("Forge model", self.cli, "forge")
        mode = ["--headless"] if self.args.headless else []
        self.inside(
            "Configure launcher", self.cli, "configure", *mode, "--realtime-sync-cycle-msec", "50"
        )
        self.inside("Build runtime", self.cli, "build", *mode)
        self.inside("Arm doctor", self.cli, "doctor")
        print(f"[OK] Installed {self.args.robot} in {self.work}")


def main(argv=None):
    args = arguments(argv)
    installer = Installer(args)
    try:
        if args.action == "test":
            if not installer.python.is_file():
                raise RuntimeError(f"Run ./install.sh --robot {args.robot} --headless first.")
            installer.inside("Arm doctor", installer.cli, "doctor")
            installer.inside("Motion smoke test", installer.cli, "smoke", "--verify-motion")
        else:
            check_host()
            if not args.check:
                installer.install()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"error: {installer.stage}: {exc}", file=sys.stderr)
        if not args.check:
            print("Correct the error above and rerun the same command.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
