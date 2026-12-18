#!/usr/bin/env bash
# Shared bootstrap for install.sh, run.sh and test.sh.
set -eu

python_candidates=(python3)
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
    if [[ ! -x "$prefix/opt/ruby/bin/ruby" ]]; then
        echo "Install Homebrew Ruby with brew install ruby." >&2
        exit 1
    fi
    # Keep using Homebrew tools even with an active venv.
    python_candidates=("$prefix"/opt/python@3.*/bin/python3.[0-9][0-9] "$prefix/bin/python3")
    export PATH="$prefix/opt/ruby/bin:$prefix/bin:$PATH"
    export CMAKE_PREFIX_PATH="$prefix/opt/boost:$prefix/opt/glfw${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
    export CPLUS_INCLUDE_PATH="$prefix/opt/boost/include:$prefix/opt/glfw/include${CPLUS_INCLUDE_PATH:+:$CPLUS_INCLUDE_PATH}"
else
    # Ubuntu 22.04 keeps python3 at 3.10 for Humble. Look for a side-by-side
    # interpreter without changing the system interpreter or the caller's PATH.
    IFS=: read -r -a path_dirs <<< "$PATH"
    for directory in "${path_dirs[@]}"; do
        [[ -n "$directory" ]] || continue
        python_candidates+=("$directory"/python3.[0-9][0-9])
    done
fi

for python in "${python_candidates[@]}"; do
    if command -v "$python" >/dev/null && "$python" -I -B -c \
        'import sys; sys.exit(sys.implementation.name != "cpython" or sys.version_info[:2] < (3, 12))' \
        >/dev/null 2>&1; then
        exec "$python" -I -B "$(dirname -- "${BASH_SOURCE[0]}")/standalone.py" "$@"
    fi
done
echo "Install CPython 3.12 or later with venv support and development headers." >&2
exit 1
