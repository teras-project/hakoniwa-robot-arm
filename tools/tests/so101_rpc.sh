#!/usr/bin/env bash
# Exercise the pinned Runtime example through the SO-101 installer on Ubuntu.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(realpath "${1:?pass an installed SO-101 work directory}")
prefix="$work/foundation/install"
runtime="$(realpath ../hakoniwa-robot-runtime)"
demo="$work/servoj"
test -x "$prefix/bin/hako-cmd"
mkdir -p "$demo"
export PYTHONDONTWRITEBYTECODE=1
revision=$(git -C "$runtime" rev-parse HEAD)
echo "Robot Runtime $revision"
test "$revision" = "$(python3 -c 'import json; print(json.load(open("versions/standalone.json"))["runtime"]["revision"])')"
for name in hakoniwa-pdu-rpc hakoniwa-pdu-registry; do
    rev=$(python3 -c 'import json,sys; print(json.load(open("tools/dobot/versions.json"))[sys.argv[1]])' "$name")
    if [[ ! -d "$demo/$name" ]]; then
        git init -q "$demo/$name"
        git -C "$demo/$name" fetch --depth=1 "https://github.com/hakoniwalab/$name.git" "$rev"
        git -C "$demo/$name" checkout -q --detach FETCH_HEAD
    fi
    test "$(git -C "$demo/$name" rev-parse HEAD)" = "$rev"
done
registry="$demo/hakoniwa-pdu-registry"
rpc="$demo/hakoniwa-pdu-rpc"
python3 -m venv "$demo/venv"
python="$demo/venv/bin/python"
"$python" -m pip install Jinja2==3.1.6
(
    cd "$demo"
    mkdir -p my_robot_srvs servoj_pdu
    printf 'float64[6] joint\nfloat64 t\n---\nint32 res\n' > my_robot_srvs/ServoJ.srv
    printf 'int32 mode\n---\nint32 res\n' > my_robot_srvs/Stop.srv
    printf 'int32 unused\n---\nfloat64[6] joint\nuint64 sim_time_ns\n' > my_robot_srvs/GetAngle.srv
    printf '%s\n' my_robot_srvs_msgs/{ServoJ,Stop,GetAngle}{Request,Response}Packet > types.txt
    printf '%s\n' "$registry/idl" "$demo/idl" > search.txt
    cd "$registry"
    for srv in "$demo"/my_robot_srvs/*.srv; do
        "$python" -m generators.generate_hako_service_msgs.main "$srv" --out "$demo/idl"
    done
    "$python" -m generators.generate_hako_pdu_msgs.main "$demo/types.txt" \
        --search-path-file "$demo/search.txt" --output-dir "$demo/pdu" --incremental
    cp pdu/python/{binary_io,pdu_utils}.py "$demo/servoj_pdu/"
    cp -r "$demo"/pdu/python/{my_robot_srvs_msgs,hako_srv_msgs} "$demo/servoj_pdu/"
    touch "$demo"/servoj_pdu/{,my_robot_srvs_msgs/,hako_srv_msgs/}__init__.py
)
cmake -S "$runtime/examples/service_plugins/servoj_like" -B "$demo/plugin" \
    -DCMAKE_BUILD_TYPE=Release -DHAKO_SERVOJ_PDU_TYPES="$demo/pdu/types" \
    -DHAKO_PDU_REGISTRY_TYPES="$registry/pdu/types"
cmake --build "$demo/plugin"
cmake -S "$rpc" -B "$demo/build-rpc" -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$prefix" \
    -DHAKONIWA_PDU_REGISTRY_DIR="$registry" -DHAKO_PDU_RPC_ENABLE_SHM=ON -DHAKO_PDU_RPC_BUILD_TESTS=OFF
cmake --build "$demo/build-rpc" --target hakoniwa_pdu_rpc_shared

python3 - "$demo" <<'PY'
import json
from pathlib import Path
import sys

directory = Path(sys.argv[1])
robot = {
    "name": "SO101", "priority": 16,
    "plugin": {"library": str(directory / "plugin/libmy_servoj.so")},
    "services": [{"name": f"ArmService/{name}/SO101", "lockstep": False}
                 for name in ("ServoJ", "Stop", "GetAngle")],
}
client = {"name": "ServoJClient", "client_endpoint": {
    "nodeId": "servoj-python", "protocol": "shm", "assetName": "ServoJClientAsset",
    "deltaTimeUsec": 2000, "coreConfig": str(directory.parent / "foundation/config/cpp_core_config.json"),
}}
(directory / "robots.json").write_text(json.dumps({"robots": [robot]}))
(directory / "clients.json").write_text(json.dumps([client]))
PY
python3 "$runtime/tools/gen_rpc_service_config.py" --manifest "$demo/robots.json" \
    --pdu-out "$demo/pdu" --clients "$demo/clients.json" --output "$demo/service.json"

args=(--work-dir "$work" --robot so101 --rpc-service-config "$demo/service.json")
./install.sh "${args[@]}" --headless --environment no --non-interactive \
    --rpc-manifest "$demo/robots.json" --rpc-client tools/tests/so101_rpc_client.sh
logs="$work/recipes/so101-joint-trajectory-control/logs"
# Don't reuse any synchronization markers from a previous invocation.
rm -f "$demo/start-go" "$demo/passed"
cleanup() {
    cat "$logs"/so101-rpc-client.{out,err} || true
    ./run.sh "${args[@]}" stop
    ./run.sh "${args[@]}" status | grep '"TERMINATED"'
}
./run.sh "${args[@]}" start
trap cleanup EXIT
./run.sh "${args[@]}" status | grep '"RUNNING"'
python3 - "$logs/../build/bin/robot-arm-hakoniwa-asset" <<'PY'
from pathlib import Path
import sys

binary = Path(sys.argv[1]).resolve()
for exe in Path("/proc").glob("[0-9]*/exe"):
    try:
        if exe.readlink() == binary:
            process = exe.parent
            break
    except (PermissionError, FileNotFoundError):
        continue
else:
    raise SystemExit(f"Cannot find running simulator {binary}")
library = next(line.split()[-1] for line in (process / "maps").read_text().splitlines() if "/libmujoco.so." in line)
print("Loaded", library)
if not library.endswith("/libmujoco.so.4.2.0"):
    raise SystemExit("Unexpected MuJoCo runtime")
PY
HAKO_CONFIG_PATH="$work/foundation/config/cpp_core_config.json" LD_LIBRARY_PATH="$prefix/lib" \
    "$prefix/bin/hako-cmd" jmeta > "$demo/registered.json"
grep -q '"ServoJClientAsset"' "$demo/registered.json"
touch "$demo/start-go"
timeout 45 bash -c 'until [[ -f "$1" ]]; do sleep .2; done' _ "$demo/passed"
