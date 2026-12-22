"""Exercise the Linux Docker entry point without a daemon or ROS installation."""

import os
from pathlib import Path
import subprocess

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "docker/arm.bash"


@pytest.fixture
def docker(tmp_path, monkeypatch):
    program = tmp_path / "docker"
    program.write_text("""#!/usr/bin/env bash
printf '%s\\n' "$@" >> "$TRACE"
if [[ $1 == "${INTERRUPT:-}" ]]; then
    kill -TERM "$PPID"
    sleep 0.05
fi
if [[ $1 == create ]]; then
    echo container-id
elif [[ $1 == start ]]; then
    exit "${RESULT:-0}"
fi
""")
    program.chmod(0o755)
    trace = tmp_path / "trace"
    root = tmp_path / "generated arms"
    monkeypatch.setenv("TRACE", str(trace))
    monkeypatch.setenv("HAKONIWA_DOCKER_ROOT", str(root))
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("DOCKER_NETWORK", "host")
    monkeypatch.setenv("HAKONIWA_WORK_DIR", "/existing/host/work")
    return root, trace


@pytest.mark.parametrize("robot", ["nova5", "fr5", "so101"])
def test_arm_build_and_smoke(docker, robot, monkeypatch):
    root, trace = docker
    slot = root / robot
    args = ["--robot", robot]
    subprocess.run([SCRIPT, "check", *args], check=True)
    assert not root.exists()
    assert "--check" in trace.read_text().splitlines()
    trace.write_text("")
    subprocess.run([SCRIPT, "install", *args], check=True)
    build = trace.read_text().splitlines()
    assert f"type=bind,src={slot},dst=/workspace" in build
    assert f"{os.getuid()}:{os.getgid()}" in build
    assert build[build.index("--network") + 1] == "bridge"
    assert build[build.index("./install.sh") + 1 : build.index("start")] == [
        *args,
        "--ros2",
        "jazzy",
        "--inherit-env",
        "--headless",
        "--non-interactive",
    ]
    trace.write_text("")
    (slot / "work").mkdir()
    (slot / "work/standalone-versions.json").write_text("{}")
    monkeypatch.setenv("RESULT", "37")
    result = subprocess.run([SCRIPT, "test", *args])
    assert result.returncode == 37
    test = trace.read_text().splitlines()
    assert test[test.index("--network") + 1] == "none"
    assert "--ipc=private" in test
    assert "--rm" in test and "--init" in test and "--read-only" in test
    assert "/workspace/work/foundation/runtime/mmap:mode=1777" in test
    assert f"/workspace/work/recipes/{robot}-joint-trajectory-control/runtime:mode=1777" in test
    assert f"HAKO_DOCKER_PARENT_NETNS={os.readlink('/proc/self/ns/net')}" in test
    assert "/existing/host/work" not in trace.read_text()
    assert test[test.index("./test.sh") + 1 : test.index("start")] == [
        *args,
        "--ros2",
        "jazzy",
        "--inherit-env",
        "--smoke",
    ]
    assert test[-6:] == ["start", "--attach", "container-id", "rm", "-f", "container-id"]


@pytest.mark.parametrize("stage", ["create", "start"])
def test_interruption_removes_only_the_created_container(docker, monkeypatch, stage):
    _, trace = docker
    monkeypatch.setenv("INTERRUPT", stage)
    result = subprocess.run([SCRIPT, "install", "--robot", "fr5"], timeout=5)
    assert result.returncode == 143
    commands = trace.read_text().splitlines()
    assert ("start" in commands) == (stage == "start")
    assert commands[-3:] == ["rm", "-f", "container-id"]


def test_invalid_or_shared_directory_never_runs_docker(docker):
    root, trace = docker
    root.mkdir()
    (root / "nova5").symlink_to(root / "fr5")
    for action, robot in [("test", "fr5"), ("install", "../fr5"), ("install", "nova5")]:
        assert subprocess.run([SCRIPT, action, "--robot", robot]).returncode
    assert not trace.exists()


def test_desktop_compares_live_network_namespaces(monkeypatch):
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    import desktop

    mode = "bridge"
    def docker(*argv, **kwargs):
        if argv[0] == "inspect":
            return mode
        assert argv[0] == "run" and argv[-1] == "/proc/self/ns/net"
        return "net:[42]"

    host = SimpleNamespace(image="jazzy")
    monkeypatch.setattr(desktop, "docker", docker)
    monkeypatch.setattr(desktop.platform, "system", lambda: "Darwin")
    with pytest.raises(RuntimeError, match="network isolation"):
        desktop.Desktop.isolation_reference(host, "container")
    mode = "none"
    assert desktop.Desktop.isolation_reference(host, "container") == "net:[42]"
    if sys.platform.startswith("linux"):
        monkeypatch.setattr(desktop.platform, "system", lambda: "Linux")
        assert desktop.Desktop.isolation_reference(host, "container") == str(Path("/proc/self/ns/net").readlink())


def test_relay_keeps_concurrent_rpc_streams_separate(monkeypatch):
    import io
    import socket
    from contextlib import ExitStack

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    from desktop_relay import HEADER, OPEN, Relay

    frames = [(1, None), (2, None), (2, b"angle"), (1, b"mode"),
              (1, b""), (2, b"\x00result"), (2, b"")]
    data = b"".join(HEADER.pack(key, OPEN if data is None else len(data)) + (data or b"")
                    for key, data in frames)
    with ExitStack() as stack:
        a, b, c, d = [stack.enter_context(s) for _ in range(2) for s in socket.socketpair()]
        streams = iter([a, c])
        monkeypatch.setattr(socket, "create_connection", lambda *args, **kw: next(streams))
        Relay(io.BytesIO(data), io.BytesIO()).run(54020)
        for peer, expected in ((b, b"mode"), (d, b"angle\x00result")):
            peer.settimeout(2)
            with peer.makefile("rb") as response:
                assert response.read() == expected


def test_relay_handles_immediate_close_on_open(monkeypatch):
    import io
    import socket

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    from desktop_relay import Relay

    relay = Relay(io.BytesIO(), io.BytesIO())
    sock, peer = socket.socketpair()
    with sock, peer:
        def respond(key, data):
            if data is None:
                assert relay.connections[key] is sock
                relay.close(key)

        monkeypatch.setattr(relay, "write", respond)
        relay.attach(7, sock, announce=True)
        assert sock.fileno() == -1 and not relay.connections


def test_desktop_build_parallelism_is_opt_in(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    import desktop

    key = "HAKONIWA_DESKTOP_BUILD_JOBS"
    monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("MAKEFLAGS", "-j32")
    monkeypatch.setenv("CMAKE_BUILD_PARALLEL_LEVEL", "32")
    assert desktop.build_options() == []
    monkeypatch.setenv(key, "4")
    assert desktop.build_options() == ["--env", "CMAKE_BUILD_PARALLEL_LEVEL=4", "--env", "MAKEFLAGS=-j4"]
    for invalid in ["0", "-1", "4 -k"]:
        monkeypatch.setenv(key, invalid)
        with pytest.raises(ValueError, match=key):
            desktop.build_options()
