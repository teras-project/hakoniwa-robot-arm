"""Opt-in standalone workspace for compatible POSIX robot arms."""

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from install_state import digest, files, toolchain


def group(root, env):
    # Each group owns one Foundation prefix. Its receipts contain absolute paths.
    return digest([root, toolchain(env), files(root / "versions/standalone.json",
                   *sorted((root / "recipes").glob("*/model-forge-requirements.txt")),
                   *sorted((root / "recipes").glob("*/*-joint-trajectory-control.yaml")),
                   root / "sources/models")])[:24]


@contextmanager
def exclusive(root):
    import fcntl

    root.mkdir(parents=True, exist_ok=True)
    with (root / ".installer.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f"Shared workspace in use: {root}") from exc
        yield


def prepare(inst):
    # Keep Business Pack's recipe and model paths and expose them per robot.
    directory = inst.report.parent
    directory.mkdir(parents=True, exist_ok=True)
    for name, target in (
        ("recipe", inst.work / "recipes" / inst.runtime.stem),
        ("model", inst.work / "model-forge" / inst.args.robot),
    ):
        link = directory / name
        if link.is_symlink() and link.readlink() == target:
            continue
        link.symlink_to(target, target_is_directory=True)


class NativeRuntime:
    """Link only verified binaries. Keep MuJoCo and the original RPATH together."""

    def __init__(self, root, inst):
        self.key = digest([inst.args.headless, files(root / "apps", root / "src",
                          root / "CMakeLists.txt", root / "tools/recipe/common"),
                          files(inst.work / "foundation/install/share/hakoniwa/receipts"),
                          files(inst.work / "foundation/install/lib")])
        self.directory = inst.work / "runtime" / self.key
        self.asset = self.directory / "bin/robot-arm-hakoniwa-asset"
        self.record = self.directory / "verified.json"
        self.link = inst.work / "recipes" / inst.runtime.stem / "build/bin" / self.asset.name

    def fingerprint(self):
        return digest([files(self.asset), files(self.directory / "_deps/mujoco_precompiled-src/lib")])

    def reusable(self):
        return (self.asset.is_file() and self.record.is_file()
                and self.record.read_text() == self.fingerprint())

    def link_asset(self):
        self.link.parent.mkdir(parents=True, exist_ok=True)
        if self.link.exists() and not self.link.is_symlink():
            raise RuntimeError(f"Refusing to replace a local build: {self.link}")
        with tempfile.TemporaryDirectory(dir=self.link.parent) as tmp:
            link = Path(tmp) / self.link.name
            link.symlink_to(self.asset)
            os.replace(link, self.link)

    def publish(self):
        if not self.asset.is_file():
            raise RuntimeError(f"Missing shared asset: {self.asset}")
        self.record.write_text(self.fingerprint())
