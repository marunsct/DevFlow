"""The model's pace is kept across runs, so a run that never met an idle server does not call the load its own speed.

Found in the frozen week that ended 2026-12-30: the paced clock took each run's own fastest tenth of calls as the
model's pace, and that pace ran from 3.9 to 16.6 ms an output token for one model on one server. Two products that
passed every hidden test were stopped for their budget after the clock went live. And only 3 of 317 runs carried their
waited minutes in any record, so every report quoted active minutes with the waits inside.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.graph import sprint_time_budget

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
ADDRESS = "http://model-server.test:8888/v1"
#: The model's pace alone, seconds an output token.
LONE = 0.005
CALLS = 30
OUTPUT = 2000


def _script(relative: str):
    spec = importlib.util.spec_from_file_location(relative.replace("/", "_").removesuffix(".py"), ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def data(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("MODEL_SERVER_LONE_TOKENS_PER_SECOND", raising=False)
    (tmp_path / "data" / "transcripts").mkdir(parents=True)
    return tmp_path / "data"


def _transcript(data: Path, run: str, pace: float, *, ended: datetime = NOW, served: str = "model-file-a",
                between: float = 30, side_by_side: int = 1) -> Path:
    """A run's transcript: `CALLS` calls of `OUTPUT` tokens each taking `pace` seconds a token, `side_by_side` of them
    at once, `between` seconds of tool work after each, its last record at `ended`."""
    took = OUTPUT * pace
    groups = -(-CALLS // side_by_side)
    at = ended - timedelta(seconds=groups * (took + between))
    lines = [{"at": at.isoformat(), "run_id": run, "stage": "", "kind": "provenance", "served_model": served,
              "model_address": ADDRESS}]
    for group in range(groups):
        stages = [f"specialist_backend_{n}" for n in range(side_by_side)]
        for stage in stages:
            lines.append({"at": at.isoformat(), "run_id": run, "stage": stage, "kind": "model_request"})
        at += timedelta(seconds=took)
        for stage in stages:
            lines.append({"at": at.isoformat(), "run_id": run, "stage": stage, "kind": "model_response",
                          "usage": {"input_tokens": 3000, "output_tokens": OUTPUT,
                                    "input_token_details": {"cache_read": 2900}},
                          "answered_by": "the served model", "finish_reason": "stop"})
        at += timedelta(seconds=between)
        lines.append({"at": at.isoformat(), "run_id": run, "stage": stages[0], "kind": "tool_result"})
    path = data / "transcripts" / f"{run}.jsonl"
    path.write_text("\n".join(map(json.dumps, lines)) + "\n")
    return path


def _records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def _kpis_written(path: Path) -> dict:
    """The clock's part of the run's KPI row, written as `loop.sh kpi` writes it."""
    kpi = _script("scripts/loop/kpi.py")
    records = _records(path)
    return kpi.with_the_clock({}, path, kpi.last_moment(records))


def _earlier_runs_at_the_lone_pace(data: Path, count: int = 5, served: str = "model-file-a") -> None:
    for n in range(count):
        _kpis_written(_transcript(data, f"run-earlier-{n}", LONE, ended=NOW - timedelta(days=1, hours=n),
                                  served=served))


def _call_minutes(pace: float) -> float:
    return CALLS * OUTPUT * pace / 60


def test_a_run_whose_every_call_is_three_times_slower_than_the_profile_has_most_of_its_call_time_waited(data):
    _earlier_runs_at_the_lone_pace(data)
    slow = _transcript(data, "run-on-a-loaded-day", 3 * LONE)

    clock = sprint_time_budget.run_clock(slow, NOW)

    assert clock.waited > 0.5 * _call_minutes(3 * LONE)
    assert clock.factor == 1.0
    assert clock.source == "profile"


def test_the_operator_s_declared_pace_measures_the_run_s_waits(data, monkeypatch):
    monkeypatch.setenv("MODEL_SERVER_LONE_TOKENS_PER_SECOND", f"{ADDRESS}=200")
    slow = _transcript(data, "run-on-a-loaded-day", 3 * LONE)

    clock = sprint_time_budget.run_clock(slow, NOW)

    assert clock.waited > 0.5 * _call_minutes(3 * LONE)
    assert clock.factor == 1.0 and clock.source == "declared"


def test_a_run_faster_than_the_profile_is_measured_at_its_own_pace(data):
    _earlier_runs_at_the_lone_pace(data)
    fast = _transcript(data, "run-on-a-quiet-day", LONE / 2)

    clock = sprint_time_budget.run_clock(fast, NOW)

    assert clock.source == "own"
    assert clock.waited == pytest.approx(0, abs=0.5)


def test_another_model_file_at_the_same_address_is_not_measured_against_the_first_s_profile(data):
    _earlier_runs_at_the_lone_pace(data, served="model-file-a")
    other = _transcript(data, "run-on-another-file", 3 * LONE, served="model-file-b")

    clock = sprint_time_budget.run_clock(other, NOW)

    assert clock.source == "own"
    assert clock.waited == pytest.approx(0, abs=0.5)


def test_every_run_s_kpi_row_carries_its_waited_paced_and_reference_pace_minutes(data, tmp_path):
    # Two calls at a time, each three times the lone pace: the server shared.
    _earlier_runs_at_the_lone_pace(data)
    shared = _transcript(data, "run-shared", 3 * LONE, side_by_side=2)

    row = _kpis_written(shared)
    ledger = tmp_path / "ledger.csv"
    (tmp_path / "run.json").write_text(json.dumps({"run": "run-shared", **row}))
    _script("scripts/loop/kpi_ledger.py").append(ledger, {"run": "run-shared", **row})

    assert row["waited_minutes"] > 0
    assert row["paced_minutes"] > 0
    assert row["reference_pace_minutes"] == pytest.approx(_call_minutes(LONE), rel=0.05)
    assert row["output_pace_ms"] == pytest.approx(LONE * 1000, rel=0.05)
    assert row["pace_source"] == "profile"
    header = ledger.read_text().splitlines()[0].split(",")
    assert {"waited_minutes", "paced_minutes", "reference_pace_minutes"} <= set(header)


def test_the_state_line_and_the_bench_report_show_paced_and_waited_minutes(tmp_path, capsys):
    bench, kpis = tmp_path / "bench", tmp_path / "kpi"
    bench.mkdir(), kpis.mkdir()
    (bench / "run-a.json").write_text(json.dumps({"benchmark": "notes-api", "score": 1.0, "passed": 9, "total": 9,
                                                  "harness": {"status": "completed"}}))
    (kpis / "run-a.json").write_text(json.dumps({"run": "run-a", "active_minutes": 145.0, "paced_minutes": 61.0,
                                                 "waited_minutes": 84.0, "reference_pace_minutes": 52.0}))
    ledger = tmp_path / "ledger.csv"
    ledger.write_text("run,active_minutes,paced_minutes,waited_minutes,mixed_versions\nrun-a,145.0,61.0,84.0,False\n")
    blocks = _script("scripts/loop/state_blocks.py")

    line = blocks.render(0, "abc", "abc", [], blocks.recent_scores(bench, ledger))[3]
    _script("scripts/bench/report.py").main(bench, kpis)
    report = capsys.readouterr().out.splitlines()

    assert "145 active min (61 paced, 84 waited on the model)" in line
    header = next(row for row in report if row.startswith("benchmark"))
    row = next(row for row in report if row.startswith("notes-api")).split()
    assert header.split()[-6:] == ["active", "paced", "waited", "at", "pace", "rating"]
    # Active, paced, waited and at-pace minutes, then the (absent) rating.
    assert row[-5:] == ["145", "61", "84", "52", "-"]
