#!/usr/bin/env bash
set -eu
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/tools/standalone.sh" install "$@"
