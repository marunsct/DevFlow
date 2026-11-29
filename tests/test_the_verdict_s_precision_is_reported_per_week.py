"""The share of full-hidden runs plainly delivered is reported per week, with the gaps behind the others (OR.13 J).

Measured (deep review 2026-11-29 item 12): 9 of 38 runs that passed every hidden test were not plainly delivered -
not deliverable, or delivered with cuts - and nothing tracked it; each review rebuilt the count by hand.
"""
from __future__ import annotations

import importlib.util
import json
import os
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "loop" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_full_hidden_runs_are_counted_by_verdict_per_week_with_the_gaps_behind_a_bad_one():
    gaps = _script("gap_precision")
    weeks = gaps.verdicts_by_week([
        (date(2026, 11, 24), 1.0, "delivered", ["A gap of the first kind"]),
        (date(2026, 11, 26), 1.0, "not_deliverable", ["The specification says opposite things on `limit`"]),
        (date(2026, 11, 29), 1.0, "delivered_with_cuts", ["The specification says opposite things on `title`"]),
        (date(2026, 11, 27), 0.8, "not_deliverable", ["A run that lost a hidden test"]),
        (date(2026, 11, 25), 1.0, "", ["Scored before verdicts were kept"]),
        (date(2026, 12, 1), 1.0, "delivered", []),
    ])

    assert [(w["week"], w["full"], w["plain"]) for w in weeks] == [("2026-11-23", 3, 1), ("2026-11-30", 1, 1)]
    assert dict(weeks[0]["verdicts"]) == {"delivered": 1, "not_deliverable": 1, "delivered_with_cuts": 1}
    assert dict(weeks[0]["kinds"]) == {"The specification says opposite things on": 2}
    lines = gaps.verdict_lines(weeks)
    assert any("2026-11-23" in line and "1/3" in line for line in lines)


def test_the_ledger_keeps_the_run_s_verdict(tmp_path):
    (tmp_path / "run-a.json").write_text(json.dumps({"score": 1.0, "verdict": "not_deliverable", "benchmark": "b"}))

    row = _script("kpi_ledger").with_the_scores({"run": "run-a"}, tmp_path)

    assert row["verdict"] == "not_deliverable"


def test_the_whole_table_ends_with_the_verdict_s_precision(tmp_path, capsys):
    path = tmp_path / "run-a.json"
    path.write_text(json.dumps({"score": 1.0, "verdict": "delivered_with_cuts", "completion_gaps": ["AC-3 ships deferred"]}))
    scored_on = datetime(2026, 11, 25, 12).timestamp()
    os.utime(path, (scored_on, scored_on))

    _script("gap_precision").main(["gap_precision.py", str(tmp_path)])

    out = capsys.readouterr().out
    assert "2026-11-23  0/1 plainly delivered" in out and "delivered_with_cuts 1" in out and "AC-N ships deferred" in out
