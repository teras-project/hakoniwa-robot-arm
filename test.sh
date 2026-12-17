#!/usr/bin/env bash
set -eu
exec python3.12 -I -B "$(dirname -- "${BASH_SOURCE[0]}")/tools/standalone.py" test "$@"
