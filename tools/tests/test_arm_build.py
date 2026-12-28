from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


RECIPE_DIR = Path(__file__).resolve().parents[1] / "recipe"
sys.path.insert(0, str(RECIPE_DIR))

from common import arm  # noqa: E402


class StandaloneBuildTest(unittest.TestCase):
    def test_rpc_requires_matching_provider_and_service_names(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest, config = root / "manifest.json", root / "service.json"
            plugin = root / "plugin.so"
            plugin.touch()
            services = [{"name": "ServoJ"}]
            manifest.write_text(json.dumps({"robots": [{"plugin": {"library": plugin.name}, "services": services}]}))
            config.write_text(json.dumps({"services": services}))
            self.assertEqual(arm.rpc_robots(manifest, config)[0]["plugin"]["library"], str(plugin.resolve()))
            for names in ([], services * 2, [{"name": "Stop"}]):
                config.write_text(json.dumps({"services": names}))
                with self.assertRaises(arm.RecipeError):
                    arm.rpc_robots(manifest, config)
            with self.assertRaises(arm.RecipeError):
                arm.configure(True, rpc_service_config=config)

    def test_host_profile_reopens_isolated_sources_and_honors_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory) / "work with spaces"
            composer = work / "isolated composer"
            (composer / "tools").mkdir(parents=True)
            (composer / "tools/workspace.py").write_text(
                'import os\nprint(os.environ["HAKONIWA_ROBOT_RUNTIME_ROOT"])\n'
            )
            key = "HAKONIWA_ROBOT_RUNTIME_ROOT"
            runtime = str(work / "runtime checkout")
            with (
                patch.object(arm, "workspace_work_dir", return_value=work),
                patch.dict(os.environ, {"HAKONIWA_COMPOSER": str(composer), key: runtime}),
            ):
                profile, ros_build, *_ = arm.materialize_role_profiles(ros2_tcp=True)
            output = subprocess.check_output(
                ["bash", "-c", 'source "$1" && echo "$HAKONIWA_COMPOSER"', "test", ros_build],
                text=True, env={"PATH": os.environ["PATH"]},
            )
            self.assertEqual(output.strip(), str(composer))
            for override in ({}, {key: "another path"}):
                output = subprocess.check_output(
                    ["bash", "-c", 'source "$1"', "test", profile],
                    text=True, env={"PATH": os.environ["PATH"], **override},
                )
                self.assertEqual(output.strip(), override.get(key, runtime))

    def test_build_parallelism_defaults_to_two_and_respects_cmake_override(self) -> None:
        key = "CMAKE_BUILD_PARALLEL_LEVEL"
        root = Path(__file__).parent
        workspace = SimpleNamespace(recipe_root=root, install_prefix=root / "foundation")
        consumer = SimpleNamespace(cmake_consumer_args=lambda _: [])
        with (
            patch.object(arm, "workspace_and_foundation", return_value=(object(), workspace)),
            patch.object(arm, "load_foundation_consumer_module", return_value=consumer),
            patch.object(arm, "required"),
            patch.object(arm, "environment") as environment,
            patch.object(arm, "run", return_value=0) as run,
        ):
            for env, expected in (({}, "2"), ({key: "4"}, "4")):
                with self.subTest(expected=expected):
                    environment.return_value = env
                    self.assertEqual(arm.build(root, headless=True), 0)
                    command = run.call_args.args[0]
                    self.assertEqual(command[:2], ["cmake", "--build"])
                    self.assertNotIn("--parallel", command)
                    self.assertEqual(run.call_args.kwargs["env"][key], expected)

    def test_rebuild_keeps_installed_runtime_until_explicitly_changed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = "HAKONIWA_ROBOT_RUNTIME_ROOT"
            (root / "CMakeLists.txt").write_text(
                "cmake_minimum_required(VERSION 3.21)\n"
                "project(runtime_selection NONE)\n"
                f'set({key} "${{CMAKE_CURRENT_SOURCE_DIR}}/../hakoniwa-robot-runtime" CACHE PATH "Runtime")\n'
                "add_custom_target(robot-arm-hakoniwa-asset)\n"
            )
            (root / "src").mkdir()
            (root / "src/CMakeLists.txt").touch()
            workspace = SimpleNamespace(recipe_root=root, install_prefix=root / "foundation")
            consumer = SimpleNamespace(cmake_consumer_args=lambda _: [])
            isolated = root / "sources/fr5/hakoniwa-robot-runtime"
            replacement = root / "other-runtime"
            with (
                patch.object(arm, "workspace_and_foundation", return_value=(object(), workspace)),
                patch.object(arm, "load_foundation_consumer_module", return_value=consumer),
                patch.object(arm, "arm_root", return_value=root),
                patch.object(arm, "environment", side_effect=lambda *_: os.environ.copy()),
                patch.dict(os.environ),
            ):
                for override, expected in (
                    (isolated, isolated),  # Installer selects an isolated revision.
                    (None, isolated),  # Rebuild in a new host-hako shell.
                    (replacement, replacement),
                ):
                    with self.subTest(override=override):
                        if override is None:
                            os.environ.pop(key, None)
                        else:
                            os.environ[key] = str(override)
                        self.assertEqual(arm.build(root, headless=True), 0)
                        cache = (root / "build/CMakeCache.txt").read_text()
                        self.assertIn(f"{key}:PATH={expected.as_posix()}\n", cache)

    def test_build_ignores_stale_dobot_cache_without_generated_types(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "CMakeLists.txt").write_text(
                "cmake_minimum_required(VERSION 3.21)\n"
                "project(stale_dobot_cache NONE)\n"
                "option(HAKO_ARM_ENABLE_DOBOT \"Dobot backend\" OFF)\n"
                "if(HAKO_ARM_ENABLE_DOBOT)\n"
                "  message(FATAL_ERROR \"Dobot types missing\")\n"
                "endif()\n"
                "add_custom_target(robot-arm-hakoniwa-asset)\n"
            )
            (root / "src").mkdir()
            (root / "src/CMakeLists.txt").touch()
            build_dir = root / "build"
            failed = subprocess.run(
                ["cmake", "-S", str(root), "-B", str(build_dir), "-DHAKO_ARM_ENABLE_DOBOT=ON"],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(failed.returncode, 0)
            workspace = SimpleNamespace(recipe_root=root, install_prefix=root / "foundation")
            consumer = SimpleNamespace(cmake_consumer_args=lambda _: [])
            with (
                patch.object(arm, "workspace_and_foundation", return_value=(object(), workspace)),
                patch.object(arm, "load_foundation_consumer_module", return_value=consumer),
                patch.object(arm, "arm_root", return_value=root),
                patch.object(arm, "environment", return_value=os.environ.copy()),
            ):
                self.assertEqual(arm.build(root, headless=True), 0)
            self.assertIn(
                "HAKO_ARM_ENABLE_DOBOT:BOOL=OFF",
                (build_dir / "CMakeCache.txt").read_text(),
            )


if __name__ == "__main__":
    unittest.main()
