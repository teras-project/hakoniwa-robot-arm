"""Cross-runner check of Linux-generated types with the native Windows Asset."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop
import standalone
from recipe.ros2_smoke import validate_install


def generate(work):
    inst = standalone.Installer(standalone.arguments(["install", "--work-dir", str(work)]))
    ros = desktop.Desktop(inst)
    ros.check_desktop(True)
    ros.prepare_sources()
    # Only the exported RPC inputs cross the runner boundary.
    (ros.recipe / "config/ros2-tcp").mkdir(parents=True, exist_ok=True)
    ros.export_inputs()


def verify(work):
    import standalone_windows

    inst = standalone.Installer(standalone.arguments(["install", "--work-dir", str(work)]))
    inst.vcpkg = standalone_windows.check_host(work)
    inst.ensure_stopped()
    inst.prepare_sources()
    ros = desktop.Desktop(inst)
    ros.prepare_sources()
    inst.inside("Configure virtual plant", inst.cli, "configure", "--ros2-tcp", "--headless",
                "--environment", "--realtime-sync-cycle-msec", "50")
    ros.build_native(work / "dobot-types", work / "dobot-services", ros.sources / "hakoniwa-pdu-registry")
    validate_install(ros)
    try:
        inst.inside("Start virtual plant", inst.cli, "start")
        desktop.expect_state(inst, "RUNNING")
        inst.inside("Virtual RPC and JointState", Path(__file__).with_name("windows_virtual_rpc.py"),
                    work, ros.sources)
    finally:
        if inst.session.exists():
            inst.session_command("terminate")
            desktop.expect_state(inst, "TERMINATED")


if __name__ == "__main__":
    {"generate": generate, "verify": verify}[sys.argv[1]](Path(sys.argv[2]).resolve())
