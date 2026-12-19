"""Forward one loopback TCP connection at a time through docker exec's binary pipes."""

import contextlib
import os
import socket
import subprocess
import sys
import threading


def pump(sock, reader, writer):
    def receive():
        try:
            read = reader.read1 if reader is not sys.stdin.buffer else lambda n: os.read(0, n)
            while data := read(65536):
                sock.sendall(data)
        except OSError:
            pass
        finally:
            with contextlib.suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)

    thread = threading.Thread(target=receive, daemon=True)
    thread.start()
    while data := sock.recv(65536):
        writer.write(data)
        writer.flush()


def listen(port):
    with socket.create_server(("127.0.0.1", port)) as server:
        print("ready", flush=True)
        connection, _ = server.accept()
        with connection:
            print("connected", flush=True)
            pump(connection, sys.stdin.buffer, sys.stdout.buffer)


def forward(container, port, ready, stopping):
    command = ["docker", "exec", "-i", container, "python3", "/arm/tools/desktop_relay.py", str(port)]
    while not stopping.is_set():
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            try:
                if child.stdout.readline() != b"ready\n":
                    return
                ready.set()
                if child.stdout.readline() != b"connected\n":
                    return
                with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
                    connection.settimeout(None)
                    pump(connection, child.stdout, child.stdin)
            except OSError as exc:
                print(f"TCP relay {port}: {exc}", file=sys.stderr)
            finally:
                child.stdin.close()
                if child.poll() is None:
                    try:
                        child.wait(3)
                    except subprocess.TimeoutExpired:
                        child.kill()


if __name__ == "__main__":
    listen(int(sys.argv[1]))
