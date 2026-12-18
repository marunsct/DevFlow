"""The stranger replay opens the address a started service prints when it does not listen on the `PORT` it was given.

Measured on a delivered page (every hidden test passed): its server listens on a fixed port and ignores `PORT`, as its
README says ("The server starts at http://localhost:3000"). The replay set `PORT` to a free port, asked only that one,
and called the product not deliverable - "got no answer in 15 seconds. It printed: ... served at
http://localhost:3000" - though a stranger following the README opens that address and it answers.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import start_probe, stranger_replay
from app.stacks import contract, pack_named
from app.tools import sandbox

#: A service that answers every GET on `{port}`, which it chooses itself, or on `PORT` when `{honours}`; it prints the
#: address it listens on. With `{answers}` false it prints the address and listens nowhere.
_SERVER = """\
import http.server, os, time
port = int(os.environ["PORT"]) if {honours} else {port}
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
if {answers}:
    server = http.server.HTTPServer(("127.0.0.1", port), Answer)
print(f"Notes served at http://localhost:{{port}}", flush=True)
if {answers}:
    server.serve_forever()
time.sleep(60)
"""

_README = "# Notes\n\nStart it:\n\n```sh\nsh start.sh\n```\n\nThen open the address it prints.\n"


def _a_free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _a_service(tmp_path: Path, *, honours: bool, answers: bool = True, port: int = 0) -> Path:
    contract.write(tmp_path, pack_named("python-http-api"), "notes", "Notes")
    project = tmp_path / "notes"
    project.mkdir(exist_ok=True)
    (project / "server.py").write_text(_SERVER.format(honours=honours, answers=answers, port=port or _a_free_port()))
    (project / "start.sh").write_text("#!/bin/sh\nexec python3 server.py\n")
    (project / "README.md").write_text(_README)
    return tmp_path


@pytest.fixture
def started_here(monkeypatch):
    """The README's start runs as a child of this process (in-container mode), for real, with a short wait."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")
    monkeypatch.setitem(sandbox.TIMEOUTS, "start", 10)


def _no_install(argv, category, where):
    return {"error": "no install is run here"}


def test_a_service_on_its_own_fixed_port_that_prints_it_is_started_as_written(tmp_path, started_here):
    root = _a_service(tmp_path, honours=False)

    assert stranger_replay.what_a_stranger_finds(root, runner=_no_install) == []


def test_a_service_on_the_port_it_is_given_is_started_as_written(tmp_path, started_here):
    root = _a_service(tmp_path, honours=True)

    assert stranger_replay.what_a_stranger_finds(root, runner=_no_install) == []


def test_a_service_that_prints_an_address_nothing_answers_on_still_fails_as_written(tmp_path, started_here):
    # Held, never listening: a released free port was taken by another process and answered here.
    with socket.socket() as held:
        held.bind(("127.0.0.1", 0))
        root = _a_service(tmp_path, honours=False, answers=False, port=held.getsockname()[1])

        gaps = stranger_replay.what_a_stranger_finds(root, runner=_no_install)

    assert len(gaps) == 1, gaps
    assert "the README start line fails as written" in gaps[0] and "got no answer" in gaps[0]
    # A README line that fails before the product answers is about the README: a known defect (LF.2203).
    assert not completion_verdict.is_blocking(gaps[0]) and completion_verdict.is_a_known_defect(gaps[0])


@pytest.mark.parametrize(("output", "ports"), [
    ("To-Do app served at http://localhost:3000", [3000]),
    ("Listening on https://127.0.0.1:8443/ and http://[::1]:4000", [8443, 4000]),
    ("bound 0.0.0.0:5000, also localhost:5000", [5000]),
    ("Server running on port 3000 at http://example.com:3000 and db at 10.0.0.127.0.0.1:9", []),
    ("asked http://localhost:7000 (the one given), served at http://localhost:3000", [3000]),
    ("a: localhost:1 b: localhost:2 c: localhost:3 d: localhost:4 e: localhost:99999", [1, 2, 3]),
])
def test_only_the_addresses_on_this_machine_a_service_prints_are_its_printed_ports(output, ports):
    assert start_probe.printed_ports(output, asked=7000) == ports


@pytest.mark.skipif(shutil.which("node") is None, reason="the container runner needs Node")
@pytest.mark.parametrize(("answers", "answered"), [(True, True), (False, False)])
def test_the_container_runner_asks_the_port_the_service_printed(tmp_path, answers, answered):
    """The runner a command's own container starts the README's lines with, run here as that container runs it."""
    (tmp_path / "server.py").write_text(_SERVER.format(honours=False, answers=answers, port=_a_free_port()))
    runner = Path(start_probe.__file__).with_name("start_probe.cjs")

    ran = subprocess.run(
        ["node", str(runner), "/", "3", "1200", "exec python3 server.py", start_probe.PRINTED], cwd=tmp_path,
        env={**os.environ, "PORT": str(_a_free_port())}, capture_output=True, text=True, timeout=30)
    said = json.loads(ran.stdout.strip().splitlines()[-1])

    assert ("answered" in said and said["answered"] == 200) is answered, said
    assert "served at http://localhost:" in said["output"]
