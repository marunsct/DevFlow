"""The sandbox's egress proxy (plan U2): a fetching command's only way out, and only to the listed package registries.

Found in the deep review of 2026-12-22: in container mode an install's container had Docker's `bridge` network, an
open way to anything. With `SANDBOX_INSTALL_NETWORK` set to an internal network whose only other member is this
proxy, and `SANDBOX_INSTALL_PROXY` naming it (docker-compose.sandbox.yml), a fetching command reaches the internet
only through here, and here only an HTTPS tunnel (`CONNECT host:port`) to a host on the list, on an allowed port,
is opened. Nothing is forwarded in plain HTTP: a forwarded request would fetch whatever its own header named. An
address given as a number is refused (a registry is reached by its name), so the list cannot be stepped around to
the harness's own services.

The list (`allowed-hosts.txt`, one name a line, `#` for a comment) is the operator's: a name matches itself, and
`.example.org` matches every name under example.org but not example.org itself. A toolchain that needs a host not
on it fails to fetch, saying which host; the operator adds it.

Settings (environment):
    EGRESS_LISTEN         host:port to listen on (0.0.0.0:3128)
    EGRESS_ALLOWED_HOSTS  the list's path (/egress/allowed-hosts.txt)
    EGRESS_PORTS          comma-separated ports a tunnel may reach (443)

Standard library only.
"""
from __future__ import annotations

import ipaddress
import logging
import os
import socket
import socketserver
import threading
from typing import Iterable

logger = logging.getLogger("sandbox-egress")

MOST_HEAD_BYTES = 16 * 1024
CONNECT_SECONDS = 15


def read_allowed(lines: Iterable[str]) -> tuple[frozenset[str], tuple[str, ...]]:
    """(exact names, suffixes) from the list's lines."""
    exact, suffixes = set(), []
    for line in lines:
        name = line.split("#", 1)[0].strip().lower().rstrip(".")
        if not name:
            continue
        if name.startswith("."):
            suffixes.append(name)
        else:
            exact.add(name)
    return frozenset(exact), tuple(suffixes)


def allowed(host: str, port: int, listed: tuple[frozenset[str], tuple[str, ...]], ports: Iterable[int] = (443,)) -> bool:
    """Whether a tunnel to `host:port` may be opened."""
    name = str(host or "").strip().lower().rstrip(".")
    if not name or int(port) not in set(ports):
        return False
    try:
        ipaddress.ip_address(name.strip("[]"))
        return False
    except ValueError:
        pass
    exact, suffixes = listed
    return name in exact or any(name.endswith(suffix) for suffix in suffixes)


def _pipe(source: socket.socket, target: socket.socket) -> None:
    try:
        while chunk := source.recv(65536):
            target.sendall(chunk)
    except OSError:
        pass
    finally:
        try:
            target.shutdown(socket.SHUT_WR)
        except OSError:
            pass


class Egress(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], listed: tuple[frozenset[str], tuple[str, ...]],
                 ports: Iterable[int] = (443,)) -> None:
        super().__init__(address, _Handler)
        self.listed, self.ports = listed, tuple(ports)


class _Handler(socketserver.BaseRequestHandler):
    server: Egress

    def _answer(self, status: str) -> None:
        self.request.sendall(f"HTTP/1.1 {status}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode())

    def handle(self) -> None:
        client = self.request
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = client.recv(4096)
            if not chunk or len(head) > MOST_HEAD_BYTES:
                return
            head += chunk
        line = head.split(b"\r\n", 1)[0].decode("latin-1")
        parts = line.split(" ")
        if len(parts) != 3 or parts[0].upper() != "CONNECT":
            logger.warning("refused (not a tunnel): %s", line[:200])
            self._answer("403 Forbidden")
            return
        host, _, port_text = parts[1].rpartition(":")
        try:
            port = int(port_text)
        except ValueError:
            self._answer("400 Bad Request")
            return
        if not allowed(host, port, self.server.listed, self.server.ports):
            logger.warning("refused: %s:%s is not on the list", host, port)
            self._answer("403 Forbidden")
            return
        try:
            upstream = socket.create_connection((host, port), timeout=CONNECT_SECONDS)
        except OSError as exc:
            logger.warning("could not reach %s:%s: %s", host, port, exc)
            self._answer("502 Bad Gateway")
            return
        upstream.settimeout(None)
        client.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
        rest = head.split(b"\r\n\r\n", 1)[1]
        if rest:
            upstream.sendall(rest)
        upward = threading.Thread(target=_pipe, args=(client, upstream), daemon=True)
        upward.start()
        _pipe(upstream, client)
        upward.join(timeout=5)
        upstream.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with open(os.environ.get("EGRESS_ALLOWED_HOSTS", "/egress/allowed-hosts.txt"), encoding="utf-8") as listed:
        names = read_allowed(listed)
    ports = tuple(int(p) for p in os.environ.get("EGRESS_PORTS", "443").split(",") if p.strip())
    host, _, port = os.environ.get("EGRESS_LISTEN", "0.0.0.0:3128").rpartition(":")
    server = Egress((host or "0.0.0.0", int(port)), names, ports)
    logger.info("sandbox egress on %s:%s, %d names and %d suffixes, ports %s", host, port, len(names[0]),
                len(names[1]), ports)
    server.serve_forever()


if __name__ == "__main__":
    main()
