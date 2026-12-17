#!/usr/bin/env bash
set -eu

if ! command -v python3.12 >/dev/null; then
    echo "Install CPython 3.12 first (sudo apt install python3.12 python3.12-venv python3.12-dev)." >&2
    exit 1
fi
exec python3.12 -I -B "$(dirname -- "${BASH_SOURCE[0]}")/tools/standalone.py" install "$@"
