from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


RECIPE_DIR = Path(__file__).resolve().parents[1] / "recipe"
sys.path.insert(0, str(RECIPE_DIR))

import ros2_tcp  # noqa: E402


class HostBridgeConfigTest(unittest.TestCase):
    def test_local_install_binds_loopback_without_changing_docker_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            definition = root / "pdudef.json"
            definition.write_text("{}")
            contract = ("FR5", [], definition, [])
            local = {"HAKONIWA_ROS2_TCP_BIND": "127.0.0.1", "HAKONIWA_ROS2_TCP_HOST": "127.0.0.1"}
            for env, bind, remote in ((local, "127.0.0.1", "127.0.0.1"), ({}, "0.0.0.0", "host.docker.internal")):
                with (
                    patch.dict(ros2_tcp.os.environ, env, clear=True),
                    patch.object(ros2_tcp, "resolve_pdu_contract", return_value=contract),
                    patch.object(ros2_tcp, "config_root", return_value=root),
                ):
                    ros2_tcp.configure("fr5", 54001)
                server = json.loads((root / "comm/tcp-server.json").read_text())
                client = json.loads((root / "comm/tcp-client.json").read_text())
                self.assertEqual(server["local"]["address"], bind)
                self.assertEqual(client["remote"]["address"], remote)


class HostBridgeBinaryTest(unittest.TestCase):
    def test_windows_uses_exe_suffix(self) -> None:
        with (
            patch.dict(ros2_tcp.os.environ, {}, clear=True),
            patch.object(ros2_tcp.platform, "system", return_value="Windows"),
            patch.object(ros2_tcp, "foundation_prefix", return_value=Path("C:/foundation")),
        ):
            self.assertEqual(
                ros2_tcp.host_bridge_binary("nova5"),
                Path("C:/foundation/bin/hakoniwa-pdu-web-bridge.exe"),
            )

    def test_posix_keeps_extensionless_name(self) -> None:
        with (
            patch.dict(ros2_tcp.os.environ, {}, clear=True),
            patch.object(ros2_tcp.platform, "system", return_value="Linux"),
            patch.object(ros2_tcp, "foundation_prefix", return_value=Path("/foundation")),
        ):
            self.assertEqual(
                ros2_tcp.host_bridge_binary("nova5"),
                Path("/foundation/bin/hakoniwa-pdu-web-bridge"),
            )


if __name__ == "__main__":
    unittest.main()
