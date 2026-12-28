"""Choose integration jobs from the whole PR. Unknown changes run all jobs."""

import json
import os
import subprocess
from pathlib import Path

ROBOTS = ("nova5", "fr5", "so101")
SUITES = ("standalone", "windows", "ros2", "docker")
ROS = ("ros2", "docker")


def targets(path):
    # setup.py installs this file, so a removal must still build the package.
    if path == "ros2_packages/hakoniwa_dobot/README.md" and not Path(path).is_file():
        return ROS, ROBOTS, "removed package data"
    if path.rsplit("/", 1)[-1] in ("README.md", "README.ja.md") or (
        path.startswith("docs/") and path.endswith((".md", ".gif", ".png", ".jpg"))
    ):
        return (), (), "documentation"
    if path.startswith(("recipes/iiwa14/", "sources/models/iiwa14/")) or path in (
        "tools/recipe/iiwa14.py", "tools/configure_iiwa14_mjcf.py",
    ):
        return ("standalone",), ("iiwa14",), "iiwa 14 standalone"
    if path == "tools/control/read_wrench.py":
        return ("standalone",), ("so101", "iiwa14"), "reference sensors"
    if path.startswith(("recipes/excavator/", "sources/models/excavator/")) or path in (
        "tools/recipe/excavator.py", "tools/normalize_excavator_model.py",
        "tools/configure_excavator_mobile_base.py", "tools/control/ps5_excavator_manual.py",
    ):
        return ("standalone",), ("excavator",), "Excavator standalone"
    if (path.startswith("tools/tests/test_ci_") and path.endswith(".py")) or path in (
        "tools/ci/report_weekly.py", "tools/ci/update_assets.py", "tools/ci/verify_foundation.py",
        "tools/tests/run_lightweight.sh", "tools/tests/test_arm_build.py", "tools/tests/test_arm_gamepad.py",
        "tools/tests/test_arm_motion.py", "tools/tests/test_standalone.py", "tools/tests/test_fr5_forge.py",
        "tools/tests/test_so101_model.py",
    ):
        return (), (), "lightweight tests"
    if path in ("tools/tests/desktop_rpc_ci.py", "tools/tests/windows_virtual_rpc.py"):
        return ("windows",), ("nova5",), "Windows virtual RPC"
    if path == "desktop.ps1":
        return ("windows", "docker"), ("nova5",), "Desktop entry point"
    if path in ("tools/control/arm_manual.py", "tools/control/check_gamepad.py"):
        return ("standalone",), ROBOTS, "gamepad"
    for robot in ROBOTS:
        if path.startswith((f"recipes/{robot}/", f"sources/models/{robot}/")) or path == f"tools/recipe/{robot}.py":
            return SUITES, (robot,), f"{robot} only"
    if path in ("install.ps1", "test.ps1", "run.ps1", "tools/standalone_windows.py"):
        return ("windows",), ROBOTS, "Windows"
    if path in ("install.sh", "test.sh", "tools/standalone.sh"):
        return ("standalone", *ROS), None, "Bash installer and tests"
    if path == "run.sh":
        return ("standalone", "ros2"), ("nova5",), "representative host controls"
    if path in ("tools/desktop.py", "tools/desktop_build.py", "tools/desktop_relay.py", "docker/Dockerfile.jazzy"):
        return ("docker",), ROBOTS, "Docker Desktop"
    if path in ("docker/arm.bash", "docker/create-docker-image.bash", ".dockerignore"):
        return ("docker",), ROBOTS, "Docker image or wrapper"
    if path in ("tools/install_ros2.py", "tools/recipe/ros2_smoke.py", "tools/recipe/ros2_workspace.py") or path.startswith("ros2_packages/"):
        return ROS, ROBOTS, "ROS 2"
    return SUITES, None, "shared or unknown files"


def changed_paths(base, head):
    # Compare both sides of a rename, even for unusual filenames.
    bases = subprocess.check_output(["git", "merge-base", "--all", base, head]).splitlines()
    if len(bases) != 1:
        raise ValueError("ambiguous merge base")
    diff = subprocess.check_output([
        "git", "diff", "--no-renames", "--name-only", "-z", bases[0].decode(), head, "--"
    ])
    return diff.decode().split("\0")[:-1]


def robots_for(suite):
    return (*ROBOTS, "excavator", "iiwa14") if suite == "standalone" else ROBOTS


def select(paths):
    selected = {suite: set() for suite in SUITES}
    reasons = set()
    if not paths:
        return {suite: list(robots_for(suite)) for suite in SUITES}, {"missing or empty diff"}
    for path in paths:
        suites, robots, reason = targets(path)
        # Windows builds Linux RPC inputs with the Jazzy image and ROS sources.
        if "docker" in suites and "windows" not in suites and path not in (
            "docker/arm.bash", "install.sh", "test.sh", "tools/standalone.sh",
        ):
            selected["windows"].add("nova5")
            reasons.add("Windows virtual RPC")
        reasons.add(reason)
        for suite in suites:
            selected[suite].update(robots_for(suite) if robots is None else robots)
    return {suite: [r for r in robots_for(suite) if r in hits] for suite, hits in selected.items()}, reasons


def main():
    try:
        paths = changed_paths(os.environ["BASE_SHA"], os.environ["HEAD_SHA"])
    except (OSError, ValueError, subprocess.CalledProcessError):
        print("::warning::Unable to compare PR commits. Running all integration tests.")
        paths = []
    if os.environ.get("FULL_CI") == "true":
        jobs = {suite: list(robots_for(suite)) for suite in SUITES}
        reasons = {"full-ci label"}
    else:
        jobs, reasons = select(paths)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output, Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        print("## PR coverage\n\nLightweight tests always run. Changes:", ", ".join(sorted(reasons)), "\n", file=summary)
        for suite, robots in jobs.items():
            print(f"{suite}={json.dumps(robots)}", file=output)
            print(f"- {suite}: {', '.join(robots) or 'skipped'}", file=summary)


if __name__ == "__main__":
    main()
