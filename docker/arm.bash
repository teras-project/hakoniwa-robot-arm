#!/usr/bin/env bash
# Non-interactive, headless Jazzy workflow for Linux Docker Engine.
set -euo pipefail

usage() {
    echo 'Usage: docker/arm.bash {check|install|test} --robot {nova5|fr5|so101}'
    echo 'Build the image first with docker/create-docker-image.bash jazzy.'
}

case ${1:-} in
    -h|--help) usage; exit 0 ;;
    check|install|test) action=$1 ;;
    *) usage >&2; exit 2 ;;
esac
if [[ $# != 3 || $2 != --robot ]]; then usage >&2; exit 2; fi
case $3 in
    nova5|fr5|so101) robot=$3 ;;
    *) usage >&2; exit 2 ;;
esac
if [[ $(uname -s) != Linux ]]; then
    echo 'This workflow requires a Linux host and local Docker Engine.' >&2
    exit 1
fi
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
root=${HAKONIWA_DOCKER_ROOT:-"$(dirname -- "$repo")/work-docker-arms"}
slot=$(realpath -m -- "$root/$robot")
if [[ -L $root/$robot || $slot == *,* || $repo == *,* || "$repo/" == "$slot/"* || "$slot/" == "$repo/"* ]]; then
    echo "Use a separate directory per robot and paths without commas." >&2
    exit 1
fi
if [[ $action == install ]]; then
    mkdir -p "$slot"
fi
if [[ -e $slot && ( ! -O "$slot" || ! -d "$slot" || ! -w "$slot" ) ]]; then
    echo "Select a writable HAKONIWA_DOCKER_ROOT outside $repo, owned by the current user." >&2
    exit 1
fi
arm=/workspace/hakoniwa-robot-arm
work=/workspace/work
echo "Docker Jazzy ($robot): $repo -> $arm (read-only)"
opts=(--rm --pull never --init --ipc=private --user "$(id -u):$(id -g)" --cap-drop=ALL
    --security-opt=no-new-privileges --workdir "$arm"
    --mount "type=bind,src=$repo,dst=$arm,readonly" --entrypoint /usr/bin/env)
# Start outside the image's ROS setup. Only the installer's ROS subprocesses
# source the Jazzy overlays. Do not forward host ROS or Foundation variables.
environment=(-i PATH=/usr/bin:/bin HOME=/tmp LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
    HAKONIWA_WORK_DIR="$work")
args=(--robot "$robot" --ros2 jazzy --inherit-env)
case $action in
    check)
        opts+=(--network none)
        command=(./install.sh "${args[@]}" --check)
        ;;
    install)
        echo "Install: $slot -> /workspace"
        # Pre-create the nested mount point as the calling user.
        mkdir -p "$slot/hakoniwa-robot-arm"
        opts+=(--network bridge --mount "type=bind,src=$slot,dst=/workspace")
        environment+=(MAKEFLAGS=-j4 CMAKE_BUILD_PARALLEL_LEVEL=4 CCACHE_DIR=/workspace/.ccache
            CCACHE_MAXSIZE=512M CCACHE_COMPILERCHECK=content
            CMAKE_C_COMPILER_LAUNCHER=ccache CMAKE_CXX_COMPILER_LAUNCHER=ccache)
        command=(./install.sh "${args[@]}" --headless --non-interactive)
        ;;
    test)
        if [[ ! -f "$slot/work/standalone-versions.json" ]]; then
            echo "Run docker/arm.bash install --robot $robot first." >&2
            exit 1
        fi
        active=work
        if [[ -L "$slot/work/active-profiles" ]]; then
            link=$(readlink "$slot/work/active-profiles")
            if [[ $link =~ ^generations/[0-9a-f]{24}/profiles$ ]]; then
                active=work/${link%/profiles}
                [[ $(realpath "$slot/$active") == "$slot/$active" ]] || exit 1
            elif [[ $link != profiles ]]; then
                echo "Invalid active ROS profile link" >&2
                exit 1
            fi
        fi
        work=/workspace/$active
        recipe=$active/recipes/$robot-joint-trajectory-control
        # The read-only workspace needs existing targets for nested mounts.
        mkdir -p "$slot/$recipe"/{runtime,logs} "$slot/$active/foundation/runtime/mmap"
        logs=$(mktemp -d "$slot/ros2-test-XXXXXXXX")
        echo "ROS 2 test logs on host: $logs"
        # Workspace doctor refreshes Foundation's activation scripts and Python bootstrap.
        opts+=(--network none --read-only --mount "type=bind,src=$slot,dst=/workspace,readonly"
            --mount "type=bind,src=$slot/$active/foundation,dst=$work/foundation"
            --tmpfs /tmp:mode=1777 --tmpfs /run:mode=1777
            --tmpfs "/workspace/$recipe/runtime:mode=1777"
            --tmpfs "$work/foundation/runtime/mmap:mode=1777"
            --mount "type=bind,src=$logs,dst=/workspace/$recipe/logs")
        environment+=(HAKO_DOCKER_PARENT_NETNS="$(readlink /proc/self/ns/net)" GIT_OPTIONAL_LOCKS=0)
        command=(./test.sh "${args[@]}" --smoke)
        ;;
esac

# Do not start the workload until its ID is known. Let the foreground create
# finish recording it even when the terminal interrupts the whole process group.
cid=
client=
cleanup() {
    trap '' INT TERM
    if [[ -n $cid ]]; then
        docker rm -f "$cid" >/dev/null 2>&1 || true
    fi
    if [[ -n $client ]]; then
        wait "$client" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cid=$(
    trap '' INT TERM
    exec docker create "${opts[@]}" "${IMAGE_NAME:-hakoniwa-arm-dev}:jazzy" \
        "${environment[@]}" "${command[@]}"
)
docker start --attach "$cid" &
client=$!
wait "$client"
# Docker's --rm already removed the container on success.
cid=
client=
