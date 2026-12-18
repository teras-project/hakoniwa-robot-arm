"""Native Windows host checks and Foundation toolchain selection."""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path


def toolchain() -> tuple[str, tuple[int, int]]:
    version = os.environ.get("VisualStudioVersion")
    if version == "18.0":
        return "Visual Studio 18 2026", (4, 2)
    if version == "17.0":
        return "Visual Studio 17 2022", (3, 27)
    raise RuntimeError("Start x64 Developer PowerShell for Visual Studio 2022 or 2026.")


def check_host(work: Path) -> Path:
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:2] != (3, 12)
        or sysconfig.get_platform() != "win-amd64"
        or not all(importlib.util.find_spec(module) for module in ("venv", "ensurepip"))
        or not (Path(sysconfig.get_path("include")) / "Python.h").is_file()
    ):
        raise RuntimeError("Install x64 CPython 3.12 with pip, venv and development headers.")
    if os.environ.get("VSCMD_ARG_TGT_ARCH") != "x64" or not all(
        shutil.which(tool) for tool in ("cl.exe", "dumpbin.exe", "rc.exe")
    ):
        raise RuntimeError(
            "Install Visual Studio 2022 or 2026 Desktop development with C++ and the Windows SDK. "
            "Run from Developer PowerShell with -Arch amd64 -HostArch amd64."
        )
    for tool in ("git.exe", "ruby.exe", "cmake.exe"):
        if not shutil.which(tool):
            raise RuntimeError(f"Install {tool} and add it to PATH.")
    version = subprocess.check_output(["cmake", "--version"], text=True).split()[2]
    generator, minimum = toolchain()
    if tuple(map(int, version.split(".")[:2])) < minimum:
        raise RuntimeError(
            f"{generator} requires CMake >= {minimum[0]}.{minimum[1]} (found {version})."
        )
    print(f"[OK] {generator}, CMake {version}")
    # Warn without blocking machines with long paths enabled.
    if len(str(work)) > 90:
        print("MSBuild may exceed MAX_PATH. Use a short HAKONIWA_WORK_DIR.", file=sys.stderr)
    vcpkg = check_vcpkg()
    config = work / "foundation/config/toolchain.json"
    if config.exists():
        saved = json.loads(config.read_text(encoding="utf-8"))["vcpkg_root"]
        if Path(saved).resolve() != vcpkg:
            raise RuntimeError(
                f"Foundation uses {saved}. Restore VCPKG_ROOT or use a new HAKONIWA_WORK_DIR."
            )
    print("[OK] Windows host prerequisites:", platform.platform(), platform.machine(), vcpkg)
    return vcpkg


def check_vcpkg() -> Path:
    value = os.environ.get("VCPKG_ROOT")
    if not value or not Path(value).is_absolute():
        raise RuntimeError("Set VCPKG_ROOT to the absolute path of your vcpkg checkout.")
    root = Path(value).resolve()
    if not all(
        (root / name).is_file() for name in ("vcpkg.exe", "scripts/buildsystems/vcpkg.cmake")
    ):
        raise RuntimeError(f"Check VCPKG_ROOT and run bootstrap-vcpkg.bat in {root}.")
    include = root / "installed/x64-windows/include"
    ports = {
        "boost-asio": "boost/asio.hpp",
        "boost-beast": "boost/beast.hpp",
        "glfw3": "GLFW/glfw3.h",
    }
    missing = [
        f"{port}:x64-windows" for port, header in ports.items() if not (include / header).is_file()
    ]
    if missing:
        raise RuntimeError(f"Run & '{root / 'vcpkg.exe'}' install " + " ".join(missing))
    return root


def mujoco_version(binary: Path, run) -> str:
    """The PE import has no version, so check the DLL copied beside the executable."""
    imports = run("dumpbin.exe", "/nologo", "/dependents", binary, capture=True)
    if not re.search(r"^\s*mujoco\.dll\s*$", imports, re.IGNORECASE | re.MULTILINE):
        raise RuntimeError(f"{binary} does not import mujoco.dll")
    dll = binary.with_name("mujoco.dll")
    if not dll.is_file():
        raise RuntimeError(f"Missing runtime DLL: {dll}")
    # Probe in a child process to release the DLL before subsequent builds.
    return run(
        sys.executable,
        "-I",
        "-c",
        "import ctypes, sys; version = ctypes.CDLL(sys.argv[1]).mj_versionString; "
        "version.restype = ctypes.c_char_p; print(version().decode('ascii'))",
        dll,
        capture=True,
    ).strip()
