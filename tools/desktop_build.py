"""Jazzy container side. Only generate ROS overlays and portable RPC inputs here."""

import os
import shutil
import tempfile
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

from install_ros2 import RosInstaller


class Overlay(RosInstaller):
    def build_native(self, types, services, registry):
        # The host compiles RPC against its own Foundation.
        pass


def run(*cmd, cwd=None):
    subprocess.run(cmd, cwd=cwd, check=True)


def build(robot):
    work = Path("/work")
    installer = SimpleNamespace(
        args=SimpleNamespace(ros2="jazzy", robot=robot), work=work, run=run,
        runtime=Path(f"{robot}-joint-trajectory-control.yaml"), env=os.environ,
    )
    overlay = Overlay(installer, Path("/arm"), work / "ros2")
    # pip writes build metadata next to the RPC source, and colcon's symlink
    # install must still resolve the source files after the build container exits.
    # Each volume is keyed by the full set of ROS pins.
    if not overlay.sources.exists():
        overlay.sources.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=overlay.sources.parent) as tmp:
            staged = Path(tmp) / "sources"
            shutil.copytree("/pinned", staged, symlinks=True)
            staged.rename(overlay.sources)
    overlay.build_overlay()


if __name__ == "__main__":
    build(sys.argv[1])
