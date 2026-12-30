"""A start that is killed gives its queue line back, no request the loop makes waits for ever, and `ready` names a
database lock wait.

Measured in the frozen week: the operator's refill wrapped `loop.sh bench` in a ten-minute time limit; a start that
waited on an API waiting on a database lock was killed by it, its queue line stayed claimed with no run (two were freed
by hand), and the retry took a different line. No request in `loop.sh` had a time limit of its own, and `ready` said
ALL READY while the start path was blocked on a lock.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOOP = ROOT / "scripts" / "loop"
sys.path.insert(0, str(LOOP))
import arms  # noqa: E402

JST = timezone(timedelta(hours=9))
SWITCH = "SPECIFICATION_SIZED_TO_THE_BRIEF"

SLOW_START_CURL = """#!/bin/sh
case "$*" in
  *auth/token*) echo '{"access_token": "t"}' ;;
  */start*) sleep 4; printf '{"detail": "busy"}\\n503\\n' ;;
  *api/runs*) echo '{"run_id": "run-stand-in"}' ;;
esac
"""
LOCK_WAIT = "\x1f".join(["4711", "95", "SELECT id FROM model_profiles ORDER BY updated_at DESC",
                         "4700 (active): ALTER TABLE model_profiles ADD COLUMN IF NOT EXISTS target TEXT"])
DOCKER = """#!/bin/sh
case "$*" in
  *psql*-F*) [ -n "$LOCK_ROWS" ] && printf '%s\\n' "$LOCK_ROWS" ;;
  *psql*) : ;;
  *exec*) echo "ALL READY" ;;
esac
"""


def _executable(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def loop(tmp_path):
    (tmp_path / "scripts" / "loop").mkdir(parents=True)
    for name in ("loop.sh", "arms.py", "headline.py", "starts.py", "db_waits.py"):
        shutil.copy(LOOP / name, tmp_path / "scripts" / "loop" / name)
    for stand_in in ("disk_ready.py", "model_ready.py"):
        _executable(tmp_path / "scripts" / "loop" / stand_in, "")
    (tmp_path / "src").symlink_to(ROOT / "src")
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    (tmp_path / "data" / "loop").mkdir(parents=True)
    family = tmp_path / "benchmarks" / "some-api"
    family.mkdir(parents=True)
    (family / "brief.md").write_text("A product")
    (family / "bench.json").write_text('{"kind": "http_api", "runner": "pytest"}')
    queue = tmp_path / "reports" / "arms" / "arm-queue.json"
    queue.parent.mkdir(parents=True)
    queue.write_text(json.dumps({"switches": [SWITCH], "lines": [
        {"line": 1, "family": "some-api", "on": [SWITCH], "off": []},
        {"line": 2, "family": "some-api", "on": [], "off": [SWITCH]}]}))
    stand_ins = tmp_path / "stand-ins"
    stand_ins.mkdir()
    _executable(stand_ins / "docker", DOCKER)

    def environment(**extra):
        return {"PATH": f"{stand_ins}{os.pathsep}{os.environ['PATH']}", "LOOP_API": "http://stand-in.invalid",
                "LOOP_USER": "someone", "LOOP_PASSWORD": "x", **extra}

    return SimpleNamespace(root=tmp_path, stand_ins=stand_ins, environment=environment,
                           script=str(tmp_path / "scripts" / "loop" / "loop.sh"),
                           taken=tmp_path / "data" / "loop" / "arm-queue-taken.json")


def _taken(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def test_a_bench_killed_while_its_start_waits_gives_its_line_back(loop):
    _executable(loop.stand_ins / "curl", SLOW_START_CURL)
    bench = subprocess.Popen(["bash", loop.script, "bench"], env=loop.environment(ARM_QUEUE="1"),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and "1" not in _taken(loop.taken):
            time.sleep(0.1)
        assert "1" in _taken(loop.taken), "the bench never claimed its line"
        bench.send_signal(signal.SIGTERM)  # the caller's time limit
        bench.wait(timeout=30)
    finally:
        if bench.poll() is None:
            bench.kill()
    assert _taken(loop.taken) == {}


def _claim(taken: Path, line: int, **entry) -> None:
    current = _taken(taken)
    current[str(line)] = {"run": "", "family": "some-api", "on": [], "off": [], **entry}
    taken.write_text(json.dumps(current))


def _ended_process() -> int:
    done = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True)
    return int(done.stdout)


NOW = datetime.now(JST)


def test_a_claim_whose_holder_has_ended_is_offered_again(loop):
    _claim(loop.taken, 1, holder=_ended_process(), at=NOW.isoformat())

    line = arms.take(loop.root / "reports" / "arms" / "arm-queue.json", loop.taken)

    assert line["line"] == 1


def test_a_claim_held_by_a_live_start_is_left_alone(loop):
    _claim(loop.taken, 1, holder=os.getpid(), at=NOW.isoformat())

    line = arms.take(loop.root / "reports" / "arms" / "arm-queue.json", loop.taken)

    assert line["line"] == 2


def test_a_claim_past_its_lease_is_offered_again(loop):
    _claim(loop.taken, 1, at=(NOW - timedelta(hours=1)).isoformat())

    line = arms.take(loop.root / "reports" / "arms" / "arm-queue.json", loop.taken)

    assert line["line"] == 1


def test_a_claimed_line_whose_run_began_is_recorded_as_that_run_s_and_not_offered(loop):
    _claim(loop.taken, 1, holder=_ended_process(), at=NOW.isoformat())
    runs = arms.named_runs(f"ARM 1 some-api|run-begun|{int(NOW.timestamp())}\nARM 2 other-api|run-other|0\n")

    line = arms.take(loop.root / "reports" / "arms" / "arm-queue.json", loop.taken, runs=runs)

    assert line["line"] == 2
    assert _taken(loop.taken)["1"]["run"] == "run-begun"


def test_a_run_named_for_a_line_of_an_earlier_queue_is_not_this_queue_s():
    runs = arms.named_runs("ARM 1 some-api|run-last-week|1000\n", written="2026-12-23T08:49+09:00")

    assert runs == {}


class _SilentServer:
    """Accepts connections and never answers: an API waiting on a lock."""

    def __init__(self) -> None:
        self.socket = socket.socket()
        self.socket.bind(("127.0.0.1", 0))
        self.socket.listen(8)
        self.held: list[socket.socket] = []
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while True:
            try:
                conn, _ = self.socket.accept()
            except OSError:
                return
            self.held.append(conn)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.socket.getsockname()[1]}"

    def close(self) -> None:
        for conn in self.held:
            conn.close()
        self.socket.close()


@pytest.mark.skipif(shutil.which("curl") is None, reason="needs curl")
def test_a_request_to_an_api_that_never_answers_is_given_up(loop):
    server = _SilentServer()
    try:
        started = time.monotonic()
        done = subprocess.run(["bash", loop.script, "cancel", "run-x"], capture_output=True, text=True, timeout=60,
                              env=loop.environment(LOOP_API=server.url, LOOP_HTTP_SECONDS="2"))
        took = time.monotonic() - started
    finally:
        server.close()
    assert done.returncode != 0
    assert took < 30


def test_ready_names_a_session_waiting_on_a_database_lock_and_is_not_ready(loop):
    done = subprocess.run(["bash", loop.script, "ready"], capture_output=True, text=True, timeout=60,
                          env=loop.environment(LOCK_ROWS=LOCK_WAIT))

    lines = done.stdout.strip().splitlines()
    assert done.returncode != 0
    assert lines[-1] == "NOT ALL READY"
    named = [line for line in lines if "model_profiles ORDER BY" in line]
    assert named and "95 s" in named[0] and "ALTER TABLE model_profiles" in named[0]


def test_ready_with_no_lock_wait_is_ready(loop):
    done = subprocess.run(["bash", loop.script, "ready"], capture_output=True, text=True, timeout=60,
                          env=loop.environment(LOCK_ROWS=""))

    assert done.stdout.strip().splitlines()[-1] == "ALL READY"
