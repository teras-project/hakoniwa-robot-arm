"""Jazzy container side. Only generate ROS overlays and portable RPC inputs here."""

import os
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
    overlay.build_overlay()


if __name__ == "__main__":
    build(sys.argv[1])
