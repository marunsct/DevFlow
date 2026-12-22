"""The real Docker command line sent through the sandbox broker to a fake Docker daemon: the body a `docker run` makes
reaches the broker's check exactly as Docker would get it, and nothing is started on this machine."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path

BROKER = Path(__file__).resolve().parents[1] / "deploy" / "sandbox-broker"
#: The real command line, found before any test puts a stand-in for it on PATH.
DOCKER_CLI = shutil.which("docker")
HAS_DOCKER_CLI = DOCKER_CLI is not None


def load(name: str):
    """`validator` or `broker` from deploy/sandbox-broker, as the broker's image runs them."""
    spec = importlib.util.spec_from_file_location(name, BROKER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class FakeDocker:
    """A Docker socket: answers a ping, a create with an id, a wait with an exit code, anything else empty; records
    each create's body."""

    def __init__(self, path: Path) -> None:
        self.creates: list[dict] = []
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(str(path))
        self.server.listen(8)
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        while True:
            try:
                connection, _ = self.server.accept()
            except OSError:
                return
            data = b""
            while b"\r\n\r\n" not in data:
                data += connection.recv(65536)
            head, _, rest = data.partition(b"\r\n\r\n")
            length = next((int(line.split(b":")[1]) for line in head.split(b"\r\n")
                           if line.lower().startswith(b"content-length:")), 0)
            while len(rest) < length:
                rest += connection.recv(65536)
            line = head.split(b"\r\n")[0].decode()
            if "/containers/create" in line:
                self.creates.append(json.loads(rest[:length] or b"{}"))
                answer, status = json.dumps({"Id": "a" * 64, "Warnings": []}).encode(), "201 Created"
            elif "/_ping" in line:
                answer, status = b"OK", "200 OK"
            elif "/wait" in line:
                answer, status = json.dumps({"StatusCode": 0}).encode(), "200 OK"
            else:
                answer, status = b"", "204 No Content"
            # As Docker answers a request that asked to close: saying so, and no body to a HEAD.
            connection.sendall(f"HTTP/1.1 {status}\r\nApi-Version: 1.43\r\nContent-Type: application/json\r\n"
                               f"Connection: close\r\nContent-Length: {len(answer)}\r\n\r\n".encode()
                               + (b"" if line.startswith("HEAD ") else answer))
            connection.close()


def run_through_the_broker(argv: list[str], policy, folder: Path) -> tuple[subprocess.CompletedProcess, list[dict]]:
    """`docker <argv>` (the program's own name left out) through a broker holding `policy`; its outcome and the
    create bodies that reached Docker."""
    broker = load("broker")
    docker = FakeDocker(folder / "d.sock")
    server = broker.Broker(("127.0.0.1", 0), policy, str(folder / "d.sock"), enforce=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([DOCKER_CLI, "-H", f"tcp://127.0.0.1:{server.server_address[1]}", *argv],
                              capture_output=True, text=True, timeout=60,
                              env={**os.environ, "DOCKER_CONFIG": str(folder / "docker-config"),
                                   "DOCKER_API_VERSION": "1.43"})
    finally:
        server.shutdown()
        docker.server.close()
    return done, docker.creates
