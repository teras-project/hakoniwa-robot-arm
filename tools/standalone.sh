#!/usr/bin/env bash
# Shared bootstrap for install.sh and test.sh. Keep changes local to this process.
set -eu

if [[ "$(uname -s)" == Darwin ]]; then
    if ! xcode-select -p >/dev/null 2>&1; then
        echo "Install the Xcode Command Line Tools with xcode-select --install." >&2
        exit 1
    fi
    if ! command -v brew >/dev/null; then
        echo "Install Homebrew (https://brew.sh/) and enable brew in this shell." >&2
        exit 1
    fi
    prefix=$(brew --prefix)
    # macOS ships an older Ruby. Select the Homebrew tools even with an active venv.
    if [[ ! -x "$prefix/opt/python@3.12/bin/python3.12" || ! -x "$prefix/opt/ruby/bin/ruby" ]]; then
        echo "Install the Homebrew interpreters with brew install python@3.12 ruby." >&2
        exit 1
    fi
    export PATH="$prefix/opt/python@3.12/bin:$prefix/opt/ruby/bin:$prefix/bin:$PATH"
    export CMAKE_PREFIX_PATH="$prefix/opt/boost:$prefix/opt/glfw${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
    export CPLUS_INCLUDE_PATH="$prefix/opt/boost/include:$prefix/opt/glfw/include${CPLUS_INCLUDE_PATH:+:$CPLUS_INCLUDE_PATH}"
elif ! command -v python3.12 >/dev/null; then
    echo "Install CPython 3.12 first (sudo apt install python3.12 python3.12-venv python3.12-dev)." >&2
    exit 1
fi

exec python3.12 -I -B "$(dirname -- "${BASH_SOURCE[0]}")/standalone.py" "$@"
