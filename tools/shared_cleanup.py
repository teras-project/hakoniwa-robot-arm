"""Cleanup for explicitly registered shared installations only."""

import json
import os
import sys
import re
import shutil
import tempfile
from pathlib import Path

from install_state import files
from shared_install import exclusive

MARKER = ".arm-outputs.json"


def checked(path):
    # Reject redirected ancestors as well as dangling links, before any removal.
    if path.is_symlink() or path.resolve() != path or path.is_mount():
        raise ValueError(f"Redirected or mounted cleanup path: {path}")
    return path


def read(path):
    data = json.loads(checked(path).read_text())
    if not isinstance(data, dict):
        raise ValueError(f"Invalid installation record: {path}")
    return data


def register(inst, native, *, forged):
    """Record the generation and model contents only after a verified build."""
    work = inst.work
    marker = checked(work / MARKER)
    data = read(marker) if marker.exists() else {"work": str(work), "models": {}, "runtimes": []}
    if data.get("work") != str(work):
        raise ValueError(f"Unrecognized generation: {work}")
    model = work / "model-forge" / inst.args.robot
    if forged or inst.args.robot not in data["models"]:
        data["models"][inst.args.robot] = files(model / "install", model / "build")
    data["runtimes"] = sorted(set(data["runtimes"]) | {native.key})
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        record = Path(tmp) / MARKER
        record.write_text(json.dumps(data, indent=2) + "\n")
        record.replace(marker)


def cache_files(directory):
    # Keep CMake configuration, fetched sources, venv, RPATH dependencies and binaries.
    for path in directory.rglob("*"):
        if path.suffix in (".o", ".obj") and "CMakeFiles" in path.relative_to(directory).parts:
            if path.is_file() and "_deps" not in path.relative_to(directory).parts:
                yield checked(path)


def generation_plan(root, work, scope, robots):
    marker = work / MARKER
    data = read(marker)
    models = data.get("models")
    keys = data.get("runtimes")
    if (data.get("work") != str(work) or not isinstance(models, dict) or not models
            or not set(models) <= set(robots) or not isinstance(keys, list)
            or not all(isinstance(k, str) and re.fullmatch("[0-9a-f]{64}", k) for k in keys)):
        raise ValueError(f"Unrecognized shared installation: {work}")
    print(f"[{scope}] {work} ({', '.join(sorted(models))})")
    foundation = checked(work / "foundation")
    runtimes = [checked(work / "runtime" / key) for key in keys]
    records, outputs = [], []
    for robot in robots:
        base = checked(root / "robots" / robot)
        directory = checked(base / work.name)
        recipe = checked(work / "recipes" / f"{robot}-joint-trajectory-control")
        session = checked(recipe / "runtime/launcher-session.json")
        if session.exists() and read(session).get("state") != "TERMINATED":
            raise RuntimeError(f"Stop {robot} before cleaning {work}")
        if robot not in models:
            if directory.exists() or recipe.exists():
                raise ValueError(f"Unregistered robot in {work}: {robot}")
            continue
        report = checked(directory / "standalone-versions.json")
        if report.exists() and read(report).get("robot") != robot:
            raise ValueError(f"Mismatched installation: {report}")
        pointer = checked(base / "active-install.json")
        if pointer.exists() and read(pointer).get("generation") == work.name:
            records.append(pointer)
        records.extend([report, checked(directory / "install-state.json"), session])
        outputs.append(checked(recipe / "build"))
        if scope == "all":
            outputs.extend([checked(recipe / "config"), checked(recipe / "runtime")])
            model = checked(work / "model-forge" / robot)
            generated = [checked(model / name) for name in ("install", "build")]
            if files(*generated) == models[robot]:
                outputs.extend(generated)
            else:
                print(f"[KEEP] Modified model: {model}")
            for name, target in (("model", model), ("recipe", recipe)):
                view = directory / name
                if view.is_symlink() and view.readlink() == target:
                    outputs.append(view)
                elif view.exists() or view.is_symlink():
                    raise ValueError(f"Unexpected robot view: {view}")
    if scope == "cache":
        return [p for tree in [checked(foundation / "build"), *runtimes] for p in cache_files(tree)]
    if scope == "all":
        outputs.append(checked(work / "profiles"))
    return records + [foundation, *runtimes] + outputs


def reject_nested_mounts(root):
    # A bind mount on the same Linux filesystem is invisible to is_mount().
    if sys.platform.startswith("linux"):
        with open("/proc/self/mountinfo", "rb") as stream:
            for line in stream:
                field = line.split()[4]
                decoded = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), field)
                mount = Path(os.fsdecode(decoded))
                if mount.is_relative_to(root):
                    raise ValueError(f"Mount in shared workspace: {mount}")
    else:
        def fail(error):
            raise error

        for path, dirs, _ in root.walk(on_error=fail):
            for name in dirs:
                if (path / name).is_mount():
                    raise ValueError(f"Mount in shared workspace: {path / name}")


def cleanup(args, robots):
    root = checked(args.shared_root.expanduser().absolute())
    common = checked(root / "common")
    if not checked(root / ".installer.lock").is_file() or not common.is_dir():
        raise ValueError(f"Not a managed shared root: {root}")
    with exclusive(root):
        reject_nested_mounts(root)
        generations = [checked(p) for p in sorted(common.iterdir())
                       if re.fullmatch("[0-9a-f]{24}", p.name)]
        if not generations:
            raise ValueError(f"No shared installations in {root}")
        # Validate every generation before invalidating even the first record.
        paths = []
        for work in generations:
            if not (work / MARKER).is_file():
                raise ValueError(f"Unregistered generation, reinstall before cleanup: {work}")
            paths.extend(generation_plan(root, work, args.cleanup, robots))
        for path in paths:
            if path.is_dir() and not path.is_symlink():
                for repo in path.rglob(".git"):
                    # CMake FetchContent creates private clones under _deps.
                    if "_deps" not in repo.relative_to(path).parts:
                        raise ValueError(f"Refusing to delete checkout: {repo.parent}")
        for path in paths:
            if not path.exists() and not path.is_symlink():
                continue
            print(f"[{'DRY-RUN' if args.dry_run else 'REMOVE'}] {path}")
            if args.dry_run:
                continue
            if path.is_symlink() or path.is_file():
                path.unlink()
            else:
                shutil.rmtree(path)
