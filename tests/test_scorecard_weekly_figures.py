"""The weekly scorecard (root-cause review 2026-12-12, item T2): one table that says whether the loop is moving.

The review had to rebuild its per-week table, its false-alarm count and its per-check precision by hand. These tests
hold the figures the script computes from scored records: the week a run falls in, a not-deliverable verdict on a run
that passed every hidden test counted as a false alarm, each blocking check against the base rate, and an old record
without the new fields dated by its file's time and said to be so.
"""
from __future__ import annotations

import importlib.util
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "scorecard.py"
PROBE = "At release a harness probe still finds: a write accepts a field the specification does not allow"
REPLAY = "At release the stranger replay fails: the README start line fails as written"
NOTE = "The suite was locked with this still open: AC-6 expects a name the package does not expose"


def _scorecard():
    spec = importlib.util.spec_from_file_location("scorecard_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def record(started_at="2026-12-02T03:00:00+00:00", passed=10, total=10, verdict="delivered", gaps=(),
           quality=(6, 6), family="notes-api", **extra) -> dict:
    """A scored record as `score.py` writes it, with only what the scorecard reads."""
    found = {"benchmark": family, "passed": passed, "total": total, "score": round(passed / total, 3),
             "quality_passed": quality[0], "quality_total": quality[1], "verdict": verdict,
             "harness": {"status": "completed", "verdict": verdict}, "completion_gaps": list(gaps),
             "started_at": started_at, "harness_sha": "abc1234", "mixed_versions": False, "model": "m"}
    found.update(extra)
    return found


def runs_of(*records: dict) -> list[dict]:
    module = _scorecard()
    return [module.run_of(f"run-{i}", r, 0.0) for i, r in enumerate(records)]


def test_weeks_run_tuesday_to_monday_from_the_first_week_in_jst():
    module = _scorecard()
    runs = runs_of(
        record(started_at="2026-10-20T00:00:00+09:00"),  # the first Tuesday
        record(started_at="2026-10-26T23:00:00+09:00"),  # its Monday
        record(started_at="2026-10-26T15:30:00+00:00"),  # Monday 15:30 UTC is Tuesday 00:30 JST
        record(started_at="2026-10-19T12:00:00+09:00"),  # before the first week
    )

    weeks = module.weekly(runs)

    assert [(week, figures["runs"]) for week, figures in weeks] == [(date(2026, 10, 20), 2), (date(2026, 10, 27), 1)]


def test_a_not_deliverable_run_with_every_hidden_test_passed_is_a_false_alarm():
    module = _scorecard()
    runs = runs_of(
        record(verdict="not_deliverable"),                       # false alarm, quality held too: strict
        record(verdict="not_deliverable", quality=(5, 6)),       # false alarm by hidden tests, lost an edge
        record(verdict="not_deliverable", passed=9),             # lost a hidden test: a true alarm
        record(verdict="delivered_with_cuts"),
        record(verdict="delivered"),
    )

    figures = module.summary(runs)

    assert (figures["not_deliverable"], figures["false_alarms"], figures["strict_false_alarms"]) == (3, 2, 1)
    assert (figures["delivered"], figures["cuts"], figures["full"], figures["scored"]) == (1, 1, 4, 5)


def test_each_blocking_check_is_set_against_the_share_of_runs_that_lost_a_test():
    module = _scorecard()
    runs = runs_of(
        record(verdict="not_deliverable", gaps=[PROBE], passed=8),
        record(verdict="not_deliverable", gaps=[PROBE], quality=(4, 6)),
        record(verdict="not_deliverable", gaps=[PROBE, NOTE], passed=9),
        record(verdict="not_deliverable", gaps=[REPLAY]),
        record(verdict="not_deliverable", gaps=[REPLAY]),
        record(verdict="not_deliverable", gaps=[REPLAY, NOTE]),
        *[record(gaps=[NOTE]) for _ in range(6)],
    )

    table, losing, judged = module.precision(runs)

    assert (losing, judged) == (3, 12)
    assert table == {"At release a harness probe still finds": (3, 3),
                     "At release the stranger replay fails: the README start line fails as written": (0, 3)}
    assert module.reading(3, 3, losing / judged) == "signal"
    assert module.reading(0, 3, losing / judged) == "none: the base rate"


def test_a_record_without_the_new_fields_is_dated_by_its_file_and_says_so(tmp_path):
    module = _scorecard()
    old = record()
    for field in ("started_at", "harness_sha", "mixed_versions", "model", "verdict"):
        old.pop(field)
    old["harness"].pop("verdict")
    path = tmp_path / "run-old.json"
    path.write_text(json.dumps(old), encoding="utf-8")
    stamp = datetime(2026, 11, 4, 3, 0, tzinfo=timezone.utc).timestamp()
    os.utime(path, (stamp, stamp))
    (tmp_path / "run-new.json").write_text(json.dumps(record()), encoding="utf-8")

    runs = module.load(tmp_path, tmp_path / "no-ledger.csv")
    text = module.render(runs, date(2026, 12, 12))

    assert [(r["run"], r["day"], r["dated_by"], r["harness_sha"]) for r in runs] == [
        ("run-old", date(2026, 11, 4), "file time", None), ("run-new", date(2026, 12, 2), "started_at", "abc1234")]
    assert "1 of them carry no `started_at`" in text
    assert "| 2026-11-03 | 1 |" in text and "| 2026-12-01 | 1 |" in text


def test_a_run_scored_before_its_record_named_a_version_takes_it_from_the_ledger():
    module = _scorecard()
    old = record()
    old.pop("harness_sha")
    old.pop("mixed_versions")

    run = module.run_of("run-x", old, 0.0, {"harness_commits": "unknown def5678 0abc999", "mixed_versions": "True",
                                            "wall_minutes": "61.5"})

    assert (run["harness_sha"], run["mixed_versions"], run["wall_minutes"]) == ("def5678", True, 61.5)
