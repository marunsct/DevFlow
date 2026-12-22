"""In container mode, a fetching command reaches only the package registries, when the operator says so (plan U2).

Found in the deep review of 2026-12-22: installs got Docker's open `bridge` network with no outbound filter, in
container mode too, so code a dependency's install script runs could reach anything. What must hold: with
`SANDBOX_INSTALL_NETWORK` and `SANDBOX_INSTALL_PROXY` set, an install's container is on that network with the proxy in
its environment, and any other command keeps no network and no proxy; unset, an install is on `bridge` as before. The
egress proxy (`deploy/sandbox-egress`) passes a tunnel only to a listed host and port. And the one other container the
worker makes in container mode, the image probe, is shaped as a command's own, so the broker passes it.

Docker is stood in for at its edge (the command line a recording spy); the proxy is driven over a real socket.
"""
from __future__ import annotations

import importlib.util
import os
import socket
import sys
import threading
from pathlib import Path
from unittest import mock

import pytest

from app.tools import image_programs, sandbox
from tests.docker_behind_the_broker import HAS_DOCKER_CLI, load, run_through_the_broker

EGRESS = Path(__file__).resolve().parents[1] / "deploy" / "sandbox-egress" / "egress.py"


class _Docker:
    """The docker command line: each `docker run` recorded whole."""

    def __init__(self) -> None:
        self.runs: list[list[str]] = []

    def __call__(self, cmd, **_kwargs):
        if cmd[1:2] == ["run"]:
            self.runs.append(list(cmd))
        return mock.Mock(stdout="", stderr="", returncode=0)


def _environment_of(cmd: list[str]) -> dict[str, str]:
    return dict(cmd[i + 1].split("=", 1) for i, part in enumerate(cmd) if part == "--env")


def _a_command(monkeypatch, tmp_path, command: list[str], category: str, **settings) -> list[str]:
    docker = _Docker()
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/docker" if name == "docker" else None)
    monkeypatch.setattr("subprocess.run", docker)
    monkeypatch.setattr(sandbox, "validate_command", lambda argv, *_a, **_k: [str(part) for part in argv])
    environment = {"ALLOW_COMMAND_EXECUTION": "true", "SANDBOX_EXECUTION_MODE": "container",
                   "PACKAGE_LOOKUP_ENABLED": "false", **settings}
    with mock.patch.dict(os.environ, environment):
        for name in ("SANDBOX_INSTALL_NETWORK", "SANDBOX_INSTALL_PROXY"):
            if name not in settings:
                os.environ.pop(name, None)
        sandbox.SandboxExecutor.execute(command, repo_root=str(tmp_path), category=category, for_the_harness=True)
    assert docker.runs, "no container was started"
    return docker.runs[-1]


EGRESS_SETTINGS = {"SANDBOX_INSTALL_NETWORK": "devflow-sandbox-egress",
                   "SANDBOX_INSTALL_PROXY": "http://sandbox-egress:3128"}


def test_an_install_goes_out_only_through_the_egress_proxy_when_the_operator_sets_one(monkeypatch, tmp_path):
    cmd = _a_command(monkeypatch, tmp_path, ["npm", "install"], "install", **EGRESS_SETTINGS)

    assert cmd[cmd.index("--network") + 1] == "devflow-sandbox-egress"
    environment = _environment_of(cmd)
    assert environment["HTTPS_PROXY"] == environment["https_proxy"] == "http://sandbox-egress:3128"
    assert "-Dhttps.proxyHost=sandbox-egress -Dhttps.proxyPort=3128" in environment["JAVA_TOOL_OPTIONS"]


def test_a_command_that_does_not_fetch_keeps_no_network_and_no_proxy(monkeypatch, tmp_path):
    cmd = _a_command(monkeypatch, tmp_path, ["python", "-m", "pytest"], "test", **EGRESS_SETTINGS)

    assert cmd[cmd.index("--network") + 1] == "none"
    assert "HTTPS_PROXY" not in _environment_of(cmd)


def test_unset_an_install_has_the_open_network_as_before(monkeypatch, tmp_path):
    cmd = _a_command(monkeypatch, tmp_path, ["npm", "install"], "install")

    assert cmd[cmd.index("--network") + 1] == "bridge"
    assert "HTTPS_PROXY" not in _environment_of(cmd)


# --- the egress proxy -----------------------------------------------------------------------------------------------

def _egress():
    spec = importlib.util.spec_from_file_location("egress", EGRESS)
    module = importlib.util.module_from_spec(spec)
    sys.modules["egress"] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("host, port, allowed", [
    ("registry.npmjs.org", 443, True),
    ("files.pythonhosted.org", 443, True),
    ("REGISTRY.NPMJS.ORG.", 443, True),
    ("evil.example", 443, False),
    ("registry.npmjs.org.evil.example", 443, False),
    ("npmjs.org", 443, False),
    ("registry.npmjs.org", 22, False),
    ("10.0.0.5", 443, False),
    ("db", 5432, False),
])
def test_the_proxy_tunnels_only_to_a_listed_host_and_port(host, port, allowed):
    egress = _egress()
    listed = egress.read_allowed(["registry.npmjs.org", "# a comment", ".pythonhosted.org", ""])

    assert egress.allowed(host, port, listed, ports=(443,)) is allowed


def test_a_refused_tunnel_never_connects_and_an_allowed_one_carries_bytes(tmp_path):
    egress = _egress()
    upstream = socket.socket()
    upstream.bind(("127.0.0.1", 0))
    upstream.listen(1)
    port = upstream.getsockname()[1]

    def echo():
        connection, _ = upstream.accept()
        connection.sendall(connection.recv(1024).upper())
        connection.close()

    threading.Thread(target=echo, daemon=True).start()
    server = egress.Egress(("127.0.0.1", 0), egress.read_allowed(["localhost"]), ports=(port,))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with socket.create_connection(server.server_address, timeout=5) as client:
            client.sendall(f"CONNECT evil.example:{port} HTTP/1.1\r\nHost: evil.example\r\n\r\n".encode())
            assert client.recv(1024).startswith(b"HTTP/1.1 403")
        with socket.create_connection(server.server_address, timeout=5) as client:
            client.sendall(f"CONNECT localhost:{port} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
            assert client.recv(1024).startswith(b"HTTP/1.1 200")
            client.sendall(b"hello")
            assert client.recv(1024) == b"HELLO"
    finally:
        server.shutdown()
        upstream.close()


def test_plain_http_to_a_listed_host_is_refused_too():
    """Only tunnels: a forwarded plain request would let the proxy fetch anything a header names."""
    egress = _egress()
    server = egress.Egress(("127.0.0.1", 0), egress.read_allowed(["registry.npmjs.org"]), ports=(443,))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with socket.create_connection(server.server_address, timeout=5) as client:
            client.sendall(b"GET http://registry.npmjs.org/ HTTP/1.1\r\nHost: registry.npmjs.org\r\n\r\n")
            assert client.recv(1024).startswith(b"HTTP/1.1 403")
    finally:
        server.shutdown()


# --- the image probe through the broker -----------------------------------------------------------------------------

@pytest.mark.skipif(not HAS_DOCKER_CLI, reason="needs the Docker command line")
def test_the_image_probe_is_a_command_s_container_the_broker_passes(monkeypatch, tmp_path):
    data = tmp_path / "data"
    workspace = data / "workspaces" / "t" / "workspace-run"
    workspace.mkdir(parents=True)
    monkeypatch.setenv("SANDBOX_WORKSPACE_VOLUME", "langchain_appdata")
    monkeypatch.setenv("SANDBOX_VOLUME_ROOT", str(data))

    cmd = image_programs.probe_command("harness-sandbox-python:pw1.64.0", ["python", "node"], workspace)

    assert "--entrypoint" not in cmd and cmd[-3:] == ["which", "python", "node"]
    validator = load("validator")
    policy = validator.Policy(workspace_volume="langchain_appdata", subpath_prefix="workspaces/")
    done, creates = run_through_the_broker(cmd[1:], policy, tmp_path)
    assert len(creates) == 1, done.stderr
    assert validator.create_problem(creates[0], policy) == ""


def test_the_proxy_s_list_lets_through_every_registry_the_install_check_allows():
    """Two lists of registries, one per layer: the command check (`install_egress.ALLOWED_HOSTS`, subdomains included)
    and the proxy's. A registry on the first and not the second would pass the check and then fail at the proxy."""
    from app.tools.install_egress import ALLOWED_HOSTS

    egress = _egress()
    listed = egress.read_allowed((EGRESS.parent / "allowed-hosts.txt").read_text().splitlines())

    missing = sorted(host for host in ALLOWED_HOSTS
                     if not (egress.allowed(host, 443, listed) and egress.allowed(f"a.{host}", 443, listed)))
    assert missing == []
