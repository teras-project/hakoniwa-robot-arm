"""Opt-in standalone workspace for compatible robot arms."""

import os
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from install_state import digest, files, toolchain


def windows_identity(env):
    names = ("VISUALSTUDIOVERSION", "VCTOOLSVERSION", "VCTOOLSINSTALLDIR",
             "WINDOWSSDKVERSION", "VSCMD_ARG_TGT_ARCH", "VSCMD_ARG_HOST_ARCH",
             "VCPKG_DEFAULT_TRIPLET", "VCPKG_DEFAULT_HOST_TRIPLET", "CL", "_CL_",
             "INCLUDE", "LIB", "LINK")
    values = {k.upper(): v for k, v in env.items()}
    result = {key: values.get(key) for key in names}
    compiler = shutil.which("cl.exe", path=env.get("PATH"))
    if compiler:
        result["compiler"] = files(Path(compiler))
    if values.get("VCPKG_ROOT"):
        root = Path(values["VCPKG_ROOT"])
        result["ports"] = files(root / "installed/vcpkg/status",
                                root / "scripts/buildsystems/vcpkg.cmake",
                                root / "triplets/x64-windows.cmake",
                                root / "installed/x64-windows/lib",
                                root / "installed/x64-windows/bin")
    return result


def group(root, env):
    # Each group owns one Foundation prefix. Its receipts contain absolute paths.
    identity = [root, toolchain(env), files(root / "versions/standalone.json",
                   *sorted((root / "recipes").glob("*/model-forge-requirements.txt")),
                   *sorted((root / "recipes").glob("*/*-joint-trajectory-control.yaml")),
                   root / "sources/models")]
    if sys.platform == "win32":
        identity.append(windows_identity(env))
    return digest(identity)[:24]


@contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".installer.lock").open("a+b") as lock:
        try:
            if sys.platform == "win32":
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(f"Shared workspace in use: {root}") from exc
        yield


def prepare(inst):
    # Keep Business Pack's recipe and model paths and expose them per robot.
    directory = inst.report.parent
    directory.mkdir(parents=True, exist_ok=True)
    if inst.windows:
        return  # No directory symlink privilege required.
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
        self.windows = inst.windows
        if self.windows:
            self.key = self.key[:24]
        self.directory = inst.work / "runtime" / self.key
        self.asset = self.directory / "bin/robot-arm-hakoniwa-asset"
        if self.windows:
            self.asset = self.asset.with_suffix(".exe")
        self.record = self.directory / "verified.json"
        self.link = inst.work / "recipes" / inst.runtime.stem / "build/bin" / self.asset.name

    def fingerprint(self):
        if self.windows:
            return files(self.asset.parent)
        return digest([files(self.asset), files(self.directory / "_deps/mujoco_precompiled-src/lib")])

    def reusable(self):
        return (self.asset.is_file() and self.record.is_file()
                and self.record.read_text() == self.fingerprint())

    def copy_windows_bin(self):
        # Keep the DLL search local to the recipe, replacing the whole set together.
        source, dest = self.asset.parent, self.link.parent
        if not self.asset.is_file() or not (source / "mujoco.dll").is_file():
            raise RuntimeError(f"Incomplete Windows runtime: {source}")
        if dest.resolve() != dest or (dest.exists() and not (dest / ".arm-runtime").is_file()):
            raise RuntimeError(f"Refusing to replace a local build: {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            new = Path(tmp) / "bin"
            shutil.copytree(source, new)
            (new / ".arm-runtime").write_text(self.key)
            old = Path(tmp) / "previous"
            if dest.exists():
                dest.rename(old)
            try:
                new.rename(dest)
            except OSError:
                if old.exists():
                    old.rename(dest)
                raise

    def link_asset(self):
        if self.windows:
            return self.copy_windows_bin()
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
