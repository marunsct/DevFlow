"""The start probe asks both loopback addresses, so a service that listens on `localhost` alone is found.

Measured on one run: a page's README start line (`npx serve . --listen 3000`) printed "Accepting connections at
http://localhost:3000", Node bound `localhost` to the IPv6 loopback only, the probe asked `127.0.0.1` for twelve seconds
and the stranger replay called a working product "not deliverable" though every hidden test passed.
"""
from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest

from app.acceptance import start_probe


def _ipv6_loopback_works() -> bool:
    try:
        with socket.socket(socket.AF_INET6) as probe:
            probe.bind(("::1", 0))
        return True
    except OSError:
        return False


needs_ipv6 = pytest.mark.skipif(not _ipv6_loopback_works(), reason="this host has no IPv6 loopback")


def _free_port() -> int:
    with socket.socket(socket.AF_INET6) as probe:
        probe.bind(("::1", 0))
        return int(probe.getsockname()[1])


@needs_ipv6
def test_a_service_on_the_ipv6_loopback_alone_is_answered(tmp_path: Path):
    port = _free_port()
    command = f"{sys.executable} -m http.server {port} --bind ::1"

    status, _ = start_probe._probe_here(  # noqa: SLF001 - the probe both start checks share
        tmp_path, {"PORT": str(port), "PATH": "/usr/bin:/bin"}, "/", command, wait=8)

    assert "answered" in status, status


def test_both_loopback_addresses_are_asked():
    assert start_probe.LOOPBACK_HOSTS == ("127.0.0.1", "[::1]")


def test_the_container_runner_asks_both_loopback_addresses_too():
    runner = Path(start_probe.__file__).with_name("start_probe.cjs").read_text()

    assert "'127.0.0.1'" in runner and "'::1'" in runner
