"""Content-based install decisions. A record is reusable only after verification."""

import hashlib
import json
import platform
import shutil
import sys
import tempfile
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def files(*roots):
    entries = []
    for root in roots:
        paths = sorted(root.rglob("*")) if root.is_dir() else [root]
        for path in paths:
            if "__pycache__" in path.parts or ".git" in path.parts or path.suffix == ".pyc":
                continue
            if path.is_file():
                with path.open("rb") as stream:
                    entries.append((str(path), hashlib.file_digest(stream, "sha256").hexdigest()))
    return digest(entries) if entries else None


def toolchain(env):
    tools = {}
    for name in ("cmake", env.get("CC", "cc"), env.get("CXX", "c++")):
        path = shutil.which(name, path=env.get("PATH"))
        if path:
            stat = Path(path).stat()
            tools[name] = (path, stat.st_size, stat.st_mtime_ns)
    flags = {k: v for k, v in env.items() if k != "CMAKE_BUILD_PARALLEL_LEVEL" and k.startswith(("CMAKE_", "HAKO_", "HAKONIWA_"))
             or k in ("CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS", "CPPFLAGS", "SDKROOT",
                      "VCPKG_ROOT", "CPATH", "LIBRARY_PATH", "CPLUS_INCLUDE_PATH")}
    return digest([platform.system(), platform.machine(), sys.version, sys.executable, tools, flags])


def inputs(root, inst):
    robot = inst.args.robot
    sources = digest(inst.sources)
    base = digest([toolchain(inst.env), inst.args.ros2, robot, sources,
                   files(inst.runtime, root / "versions/standalone.json", root / "tools/standalone.py",
                         root / "tools/install_state.py", root / "tools/standalone_windows.py")])
    scripts = files(root / "tools/recipe/common", inst.cli, root / "tools/_hakoniwa_composer.py")
    recipe = inst.forge.parent
    model_inputs = files(
        root / "sources/models" / robot,
        inst.forge,
        recipe / "forge.py",
        recipe / "actuator.yaml",
        recipe / "contact-excludes.yaml",
        recipe / "config/actuator",
        recipe / "model-forge-requirements.txt",
        root / "tools/lib",
        *sorted((root / "tools").glob("*.py")),
    )
    forge = digest([base, scripts, model_inputs])
    runtime = digest([base, scripts, inst.args.headless,
                      files(root / "CMakeLists.txt", root / "src", root / "apps")])
    config = digest([forge, runtime, inst.args.environment, files(inst.runtime.parent,
                     root / "profiles", root / "tools/recipe")])
    return dict(foundation=base, forge=forge, configure=config, runtime=runtime)


def outputs(inst):
    recipe = inst.work / "recipes" / inst.runtime.stem
    prefix = inst.work / "foundation/install"
    return {
        "foundation": files(
            inst.python, inst.work / "foundation/config/cpp_core_config.json",
            prefix / "bin", prefix / "lib", prefix / "lib64", prefix / "include", prefix / "share",
        ),
        "forge": files(inst.work / "model-forge" / inst.args.robot / "install"),
        "configure": files(recipe / "config", inst.work / "profiles"),
        "runtime": files(recipe / "build/bin"),
    }


class Plan:
    def __init__(self, root, inst):
        self.path = inst.work / "install-state.json"
        self.inputs = inputs(root, inst)
        current = outputs(inst)
        previous = {}
        if self.path.is_file() and inst.report.is_file():
            try:
                data = json.loads(self.path.read_text())
                if isinstance(data, dict) and data.get("schema") == 1:
                    previous = data
            except ValueError:
                pass
        self.steps = set()
        for name, key in self.inputs.items():
            if inst.args.force or inst.args.clean:
                reason = "requested rebuild"
            elif not previous:
                reason = "no verified state"
            elif previous.get(name) != digest([key, current[name]]) or not current[name]:
                reason = "inputs or installed files changed"
            elif "foundation" in self.steps or (name == "configure" and "forge" in self.steps):
                reason = "dependency changed"
            else:
                print(f"[SKIP] {name} (up to date)")
                continue
            self.steps.add(name)
            print(f"[BUILD] {name} ({reason})")

    def publish(self, root, inst):
        if inputs(root, inst) != self.inputs:
            raise RuntimeError("Build inputs changed during installation. Retry the installation.")
        artifacts = outputs(inst)
        if not all(artifacts.values()):
            raise RuntimeError("Missing installed artifacts. Retry the installation.")
        state = {k: digest([v, artifacts[k]]) for k, v in self.inputs.items()}
        with tempfile.TemporaryDirectory(dir=inst.work) as tmp:
            path = Path(tmp) / self.path.name
            path.write_text(json.dumps(dict(schema=1, **state), indent=2) + "\n")
            path.replace(self.path)
