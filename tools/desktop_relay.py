"""Carry simultaneous loopback connections over one docker exec stream per port."""

import contextlib
import itertools
import socket
import struct
import subprocess
import sys
import threading

# A new connection has its own stream ID. Empty DATA closes that stream.
HEADER = struct.Struct("!II")
OPEN = 0xffffffff
CHUNK = 65536


class Relay:
    def __init__(self, reader, writer):
        self.reader = reader
        self.writer = writer
        self.lock = threading.Lock()
        self.connections = {}
        self.closed = False

    def write(self, key, data):
        with self.lock:
            if not self.closed:
                self.writer.write(HEADER.pack(key, OPEN if data is None else len(data)))
                if data:
                    self.writer.write(data)
                self.writer.flush()

    def close(self, key):
        sock = self.connections.pop(key, None)
        if sock is not None:
            with contextlib.suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)
            sock.close()

    def attach(self, key, sock, *, announce=False):
        self.connections[key] = sock
        if announce:
            # Handle immediate peer replies before starting the DATA producer.
            self.write(key, None)

        def receive():
            try:
                while data := sock.recv(CHUNK):
                    self.write(key, data)
            except OSError:
                pass
            finally:
                self.close(key)
                with contextlib.suppress(OSError):
                    self.write(key, b"")

        threading.Thread(target=receive, daemon=True).start()

    def accept(self, server):
        for key in itertools.count(1):
            sock, _ = server.accept()
            self.attach(key, sock, announce=True)

    def run(self, port=None):
        try:
            while header := self.reader.read(HEADER.size):
                key, length = HEADER.unpack(header)
                if length == OPEN and port is not None:
                    try:
                        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
                    except OSError:
                        self.write(key, b"")
                        continue
                    sock.settimeout(None)
                    self.attach(key, sock)
                elif length == 0:
                    self.close(key)
                elif length <= CHUNK:
                    data = self.reader.read(length)
                    if len(data) != length:
                        raise EOFError("Truncated relay frame")
                    sock = self.connections.get(key)
                    if sock is not None:
                        try:
                            sock.sendall(data)
                        except OSError:
                            self.close(key)
                else:
                    raise ValueError("Invalid relay frame")
        finally:
            with self.lock:
                self.closed = True
            for key in list(self.connections):
                self.close(key)


def listen(port):
    with socket.create_server(("127.0.0.1", port)) as server:
        relay = Relay(sys.stdin.buffer, sys.stdout.buffer)
        print("ready", flush=True)
        threading.Thread(target=relay.accept, args=(server,), daemon=True).start()
        relay.run()


def forward(container, port, ready):
    command = ["docker", "exec", "-i", container, "python3", "/arm/tools/desktop_relay.py", str(port)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        if child.stdout.readline() == b"ready\n":
            ready.set()
            Relay(child.stdout, child.stdin).run(port)


if __name__ == "__main__":
    listen(int(sys.argv[1]))
