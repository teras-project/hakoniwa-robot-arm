"""CI-only native client for the local virtual Nova5 with Linux-generated types."""

from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import sys
import time


def verify(work, sources):
    sys.path[:0] = [str(work / "dobot-types/python"), str(sources / "hakoniwa-pdu-rpc/python")]
    import hakopy
    from hakoniwa_pdu.impl.shm_communication_service import ShmCommunicationService
    from hakoniwa_pdu.pdu_manager import PduManager
    from hakoniwa_pdu.pdu_msgs.sensor_msgs.pdu_conv_JointState import pdu_to_py_JointState
    from hakoniwa_pdu_rpc import RpcClient, make_typed_client

    rpc = work / "dobot-services/rpc"
    config = rpc / "rpc-client-services.json"
    library = work / "dobot-rpc-native/bin/hakoniwa_pdu_rpc.dll"
    recipe = work / "recipes/nova5-joint-trajectory-control"
    launcher = json.loads((recipe / "config/launcher.json").read_text())
    plant = next(asset for asset in launcher["assets"] if asset["name"] == "nova5-plant")
    manifest = Path(plant["args"][1])
    model = json.loads(manifest.read_text())
    state = next(c for c in model["components"] if c["type"] == "joint_state")
    channel = json.loads((manifest.parent / state["config"]).read_text())["pdu_config"]["pdu_name"]
    with ExitStack() as stack:
        for directory in (work / "foundation/install/bin", recipe / "build/bin", library.parent):
            stack.enter_context(os.add_dll_directory(directory))
        manager = PduManager()
        manager.initialize(config_path=str(manifest.parent / model["pdu_def"]),
                           comm_service=ShmCommunicationService())
        manager.start_service_nowait()
        stack.callback(manager.stop_service_nowait)
        if not hakopy.init_for_external():
            raise RuntimeError("Could not connect to the virtual plant")

        def position():
            for _ in range(50):
                if not manager.run_nowait():
                    raise RuntimeError("SHM refresh failed")
                data = manager.read_pdu_raw_data(state["pdu_robot"], channel)
                if data is not None and any(data):
                    sample = pdu_to_py_JointState(data)
                    return math.degrees(sample.position[list(sample.name).index("joint1")])
                time.sleep(0.02)
            raise RuntimeError("No Nova5 JointState")

        clients = {}
        for service in json.loads(config.read_text())["services"]:
            name = service["name"].split("/")[-1]
            if name not in ("GetAngle", "RequestControl", "ClearError", "EnableRobot",
                            "ServoJ", "Stop", "DisableRobot"):
                continue
            client = RpcClient(str(library), "dobot_ros", service["clients"][0]["name"],
                               config, str(rpc / "endpoints.json"))
            stack.callback(client.close)
            client.start()
            clients[name] = make_typed_client(client, service["name"], name,
                                              package="hakoniwa_pdu.pdu_msgs.dobot_msgs_v4_msgs")

        def call(name, **fields):
            request = clients[name].create_request()
            for key, value in fields.items():
                setattr(request, key, value)
            response = clients[name].call(request, 2_000_000)
            if response.res != 0:
                raise RuntimeError(f"Virtual {name} rejected")
            return response

        angles = json.loads(call("GetAngle").robot_return.replace("{", "[").replace("}", "]"))
        initial = position()
        if len(angles) != 6 or not all(map(math.isfinite, angles)) or abs(angles[0]) > 10:
            raise RuntimeError("Unexpected virtual posture")
        call("RequestControl")
        call("ClearError")
        call("EnableRobot")
        try:
            angles[0] += 5
            call("ServoJ", **dict(zip("abcdef", angles)), param_value=["t=1"])
            time.sleep(1.5)
            call("Stop")
            final = position()
            if not 1 < final - initial < 9:
                raise RuntimeError(f"Unexpected joint1 motion: {initial} -> {final}")
            print(f"Virtual RPC ServoJ moved joint1 from {initial} to {final} degrees")
        finally:
            call("DisableRobot")


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true" or sys.platform != "win32":
        sys.exit("Only run inside the Windows virtual plant CI job")
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
