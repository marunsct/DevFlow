"""The product's own start check ends once the product has listened on its port and run on a while (switch, off).

Measured over 14 service runs: every own start that did not fail ran to the sandbox's `start` limit, scaled to the
toolchain (80 seconds on Rust), because a service never exits; on a Rust run ten of them were 13 of its 21 idle
minutes. With `OWN_START_ENDS_WHEN_IT_LISTENS` on, the same command runs under a watcher that ends it a hold after it
first accepts a connection on its `PORT`; one that stops by itself, or never listens, is reported as before.
"""
from __future__ import annotations

import os
import socket
import subprocess
import time
from pathlib import Path

import pytest

from app.acceptance import own_start_listening, start_output

WATCHER = Path(start_output.__file__).with_name("own_start_watch.cjs")
SERVES = "require('node:http').createServer((q, a) => a.end('ok')).listen(Number(process.env.PORT), '127.0.0.1');"

pytestmark = pytest.mark.skipif(subprocess.run(["sh", "-c", "command -v node"], capture_output=True).returncode != 0,
                                reason="the watcher runs on node")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _listening(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


def _a_service(tmp_path, start: str):
    project = tmp_path / "notes-api"
    project.mkdir()
    (project / "server.js").write_text(SERVES)
    (project / "start.sh").write_text(start)
    return project


def _watch(project: Path, port: int, start: str, *, hold: int = 1, limit: int = 20):
    begun = time.monotonic()
    ended = subprocess.run(["node", str(WATCHER), str(hold), str(limit), "MARK", "--", "sh", "-c", start],
                           cwd=project, env={**os.environ, "PORT": str(port)}, capture_output=True, text=True,
                           timeout=limit + 5)
    return ended, time.monotonic() - begun


def test_a_service_that_listens_is_ended_a_hold_after_and_nothing_is_left_running(tmp_path):
    port = _free_port()
    project = _a_service(tmp_path, "exec node server.js\n")

    ended, took = _watch(project, port, "exec node server.js")

    assert ended.returncode == 0
    assert ended.stdout.strip().splitlines()[-1].startswith("MARK ")
    assert took < 10, "ended long before its 20-second limit"
    assert not _listening(port), "the product was stopped with the watcher"


def test_a_start_that_stops_by_itself_keeps_its_exit_code(tmp_path):
    project = _a_service(tmp_path, "")

    ended, _ = _watch(project, _free_port(), "echo cannot start >&2; exit 3")

    assert ended.returncode == 3
    assert "cannot start" in ended.stderr
    assert "MARK" not in ended.stdout


def test_a_service_that_never_listens_on_its_port_runs_to_the_limit_and_is_stopped(tmp_path):
    other = _free_port()
    project = _a_service(tmp_path, "")

    ended, took = _watch(project, _free_port(), f"PORT={other} exec node server.js", limit=4)

    assert ended.returncode == 124
    assert 0.5 < took < 4
    assert not _listening(other), "the product was stopped before the sandbox's limit"


def _the_check_run_here(monkeypatch, tmp_path, start: str, seen: list):
    """The own start check, with the sandbox's command run as a subprocess here."""
    _a_service(tmp_path, start)
    monkeypatch.setattr(start_output, "command_for", lambda root: (["sh", "start.sh"], "notes-api"))
    monkeypatch.setattr(own_start_listening, "HOLD_SECONDS", 1)

    def execute(repo_root, argv, where, env):
        seen.append(list(argv))
        try:
            done = subprocess.run(argv, cwd=Path(repo_root) / where, env={**os.environ, **env}, capture_output=True,
                                  text=True, timeout=20)
        except subprocess.TimeoutExpired:
            return {"returncode": 124, "stdout": "", "stderr": ""}
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    monkeypatch.setattr(start_output, "_execute", execute)


def test_with_the_switch_on_a_service_that_listened_reads_as_still_running(tmp_path, monkeypatch):
    monkeypatch.setenv("OWN_START_ENDS_WHEN_IT_LISTENS", "on")
    seen: list = []
    _the_check_run_here(monkeypatch, tmp_path, "echo serving; exec node server.js\n", seen)

    begun = time.monotonic()
    said = start_output.what_it_wrote(tmp_path)

    assert time.monotonic() - begun < 10
    assert start_output.STILL_RUNNING in said and "listened on its port" in said
    assert "(`sh start.sh`)" in said and "serving" in said and own_start_listening.MARK not in said
    assert seen[0][0] == "node" and seen[0][-2:] == ["sh", "start.sh"]
    assert not (tmp_path / own_start_listening.WATCHER).exists(), "the watcher is not left in the workspace"


def test_with_the_switch_on_a_start_that_fails_says_its_exit_code_as_before(tmp_path, monkeypatch):
    monkeypatch.setenv("OWN_START_ENDS_WHEN_IT_LISTENS", "on")
    _the_check_run_here(monkeypatch, tmp_path, "echo 'no such option' >&2; exit 2\n", [])

    said = start_output.what_it_wrote(tmp_path)

    assert "it stopped by itself with exit code 2" in said and "no such option" in said


def test_with_the_switch_off_the_start_command_goes_to_the_sandbox_as_it_is(tmp_path, monkeypatch):
    monkeypatch.setenv("OWN_START_ENDS_WHEN_IT_LISTENS", "off")
    seen: list = []
    _the_check_run_here(monkeypatch, tmp_path, "exit 0\n", seen)

    start_output.what_it_wrote(tmp_path)

    assert seen == [["sh", "start.sh"]]

