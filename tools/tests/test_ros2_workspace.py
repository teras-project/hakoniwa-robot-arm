from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch


RECIPE_DIR = Path(__file__).resolve().parents[1] / "recipe"
sys.path.insert(0, str(RECIPE_DIR))

import ros2_workspace  # noqa: E402


class PduRosSourceTest(unittest.TestCase):
    def test_core_free_and_rpc_sources_use_recorded_commits(self) -> None:
        for name in ("hakoniwa-pdu-endpoint", "hakoniwa-pdu-rpc", "hakoniwa-pdu-registry"):
            self.assertRegex(ros2_workspace.SOURCES[name], r"^[0-9a-f]{40}$")

    def test_dobot_uses_the_foundation_python_pin(self) -> None:
        path = ros2_workspace.ARM_ROOT / "versions/standalone.json"
        revision = json.loads(path.read_text())["foundation"]["hakoniwa-pdu-python"]
        self.assertRegex(revision, r"^[0-9a-f]{40}$")
        with patch.object(ros2_workspace, "run") as run:
            ros2_workspace.install_python_packages("python", {}, True)
        setup, install = run.call_args_list
        self.assertIn("setuptools>=68,<80", setup.args[0])
        self.assertIn("jinja2", setup.args[0])
        self.assertEqual(install.args[0], [
            "python", "-m", "pip", "install", "--no-build-isolation",
            f"hakoniwa-pdu @ git+https://github.com/hakoniwalab/hakoniwa-pdu-python.git@{revision}",
        ])
        with patch.object(ros2_workspace, "run") as run:
            ros2_workspace.install_python_packages("python", {}, False)
        run.assert_called_once()
        self.assertIn("hakoniwa-pdu==1.6.9", run.call_args.args[0])

    def test_installer_workspace_cannot_be_reused_by_another_recipe(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "ros-workspace.json"
            identity = ros2_workspace.check_workspace(root, "jazzy", "/work/nova5")
            marker.write_text(json.dumps({"identity": identity, "status": "building"}))
            self.assertEqual(ros2_workspace.check_workspace(root, "jazzy", "/work/nova5"), identity)
            for owner in ("/work/fr5", "/other/nova5", None):
                with self.subTest(owner=owner), self.assertRaisesRegex(ValueError, "another robot"):
                    ros2_workspace.check_workspace(root, "jazzy", owner)

    def test_installer_preserves_existing_manual_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings").write_text("keep")
            with self.assertRaisesRegex(ValueError, "unmanaged"):
                ros2_workspace.check_workspace(root, "jazzy", "/work/nova5")
            self.assertNotIn("owner", ros2_workspace.check_workspace(root, "jazzy"))

    def test_new_checkout_uses_recorded_compatible_revision(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "hakoniwa-pdu-ros"

            def clone_and_checkout(argv, **kwargs):
                if "clone" in argv:
                    path.mkdir()
                    (path / "package.xml").touch()

            with (
                patch.object(ros2_workspace, "run", side_effect=clone_and_checkout) as run,
                patch.object(ros2_workspace.subprocess, "run", return_value=SimpleNamespace(returncode=0)),
            ):
                ros2_workspace.ensure_source(path, "hakoniwa-pdu-ros")

            revision = json.loads((ros2_workspace.ARM_ROOT / "tools/dobot/versions.json").read_text())["hakoniwa-pdu-ros"]
            self.assertEqual(run.call_args_list[1], call(
                ["git", "-C", path, "checkout", "--detach", revision]))

    def test_existing_checkout_without_fix_is_rejected_without_switching_it(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "hakoniwa-pdu-ros"
            path.mkdir()
            (path / "package.xml").touch()
            with (
                patch.object(ros2_workspace, "run") as run,
                patch.object(ros2_workspace.subprocess, "run", return_value=SimpleNamespace(returncode=1)),
            ):
                with self.assertRaisesRegex(ValueError, "fetch the fix or select a compatible"):
                    ros2_workspace.ensure_source(path, "hakoniwa-pdu-ros")
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
