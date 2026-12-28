#!/usr/bin/env bash
# Launched by the Recipe before Core starts. The driver releases the client once RUNNING.
set -euo pipefail
cd "$(dirname "$0")/../.."
demo=$(dirname "$1")
export PREFIX="$demo/../foundation/install"
export HAKO_PDU_RPC_LIBRARY="$demo/build-rpc/src/libhakoniwa_pdu_rpc.so"
export PYTHONPATH="$demo/hakoniwa-pdu-rpc/python:$demo/hakoniwa-pdu-registry:$demo"
export PYTHONDONTWRITEBYTECODE=1
"$PREFIX/python/bin/python" ../hakoniwa-robot-runtime/examples/service_plugins/servoj_like/client.py \
    "$demo" recipes/so101/config/pdu/so101-pdutypes.json
touch "$demo/passed"
exec sleep 90
