"""Check the generated Dobot converters against the installed PDU library."""

import importlib
import struct


def main():
    for service in ("RobotMode", "Stop", "GetAngle"):
        name = f"{service}RequestPacket"
        module = importlib.import_module(f"hakoniwa_pdu.pdu_msgs.dobot_msgs_v4_msgs.pdu_conv_{name}")
        packet = getattr(module, name)()
        data = getattr(module, f"py_to_pdu_{name}")(packet)
        # 24 metadata bytes + 268 header bytes + 1 body byte + 3 alignment bytes.
        layout = struct.unpack_from("<III", data, 8)
        if len(data) != 296 or layout != (24, 296, 296) or data[-3:] != bytes(3):
            raise ValueError(f"{name} layout {layout}, {len(data)} bytes. "
                             "Check the PDU Registry and Python revisions.")
        print(f"{name} aligned to {len(data)} bytes")


if __name__ == "__main__":
    main()
