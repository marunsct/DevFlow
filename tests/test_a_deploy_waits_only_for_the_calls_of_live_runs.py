"""A deploy waits for the model calls of live runs only (LF.1801).

Measured: ship-live paused both runs, then deployed; the paused stage's call kept its marker under the call gate in a
pool process that stayed alive, so the marker counted as a call in flight and the deploy would have waited its
30-minute cap while both runs sat paused. The marker is a file in the gate folder; the run store is stood in for by
the live run ids the deploy passes.
"""
from __future__ import annotations

import importlib.util
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: A process id no process has (Linux pids stop at 4194304).
GONE = 999999999


def _gate_waits():
    spec = importlib.util.spec_from_file_location("gate_waits", ROOT / "scripts" / "loop" / "gate_waits.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _marker(gate: Path, run: str, pid: int, minutes_ago: float = 0.5) -> str:
    folder = gate / "inflight"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{run}__ab12cd34ef__{pid}-0123456789ab"
    (folder / name).write_text("0")
    then = time.time() - minutes_ago * 60
    os.utime(folder / name, (then, then))
    return name


def _counted(capsys, gate: Path, *args: str) -> int:
    _gate_waits().main([str(gate), *args])
    return int(capsys.readouterr().out.strip().splitlines()[-1])


def test_a_paused_run_s_call_in_a_process_still_alive_is_not_waited_for(tmp_path, capsys):
    _marker(tmp_path, "run-paused", os.getpid())

    assert _counted(capsys, tmp_path, "run-live") == 0


def test_a_live_run_s_call_and_a_call_of_no_run_are_waited_for(tmp_path, capsys):
    _marker(tmp_path, "run-live", os.getpid())
    _marker(tmp_path, "none", os.getpid())
    _marker(tmp_path, "run-paused", os.getpid())

    assert _counted(capsys, tmp_path, "run-live") == 2


def test_a_dead_process_s_call_and_one_older_than_any_call_runs_are_not_waited_for(tmp_path, capsys):
    _marker(tmp_path, "run-live", GONE)
    _marker(tmp_path, "run-live", os.getpid(), minutes_ago=45)

    assert _counted(capsys, tmp_path, "run-live") == 0


def test_when_the_run_store_cannot_be_read_every_run_s_call_is_waited_for(tmp_path, capsys):
    _marker(tmp_path, "run-paused", os.getpid())

    assert _counted(capsys, tmp_path, "--all") == 1


def test_the_calls_not_waited_for_are_named_once_asked(tmp_path, capsys):
    _marker(tmp_path, "run-paused", os.getpid())

    _gate_waits().main([str(tmp_path), "--say", "run-live"])

    said = capsys.readouterr()
    assert said.out.strip() == "0" and "run-paused" in said.err


def test_the_deploy_counts_the_calls_in_flight_with_the_live_runs_from_the_run_store():
    loop = (ROOT / "scripts" / "loop" / "loop.sh").read_text()
    deploy = loop[loop.index("\ndeploy)"):]
    deploy = deploy[:deploy.index("compose_up.sh")]
    assert "in_worker gate_waits.py \"$gate\" $say $live_runs" in deploy
    assert "status in ('running','queued','pending')" in deploy and 'live_runs="--all"' in deploy
