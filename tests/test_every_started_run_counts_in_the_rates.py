"""Every started run is a record and every rate is by starts, with an interval (Fable review 2026-12-16, C2).

Measured: failed starts were absent from `data/bench`, because `loop.sh score` stopped at "no project directory" and
wrote nothing, so "13 of 14 delivered" was 13 of 15 starts, and no rate carried an interval. These tests hold:

- a run that ended failed or cancelled with no product gets a record naming the stage and the reason;
- the scorecard counts it, prints delivered by starts with a 95% Wilson interval, and pass^2 per harness version;
- `loop.sh qualify` reads a batch table and judges the launch criteria by starts.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str, path: Path):
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


def scored(family="notes-api", passed=9, total=9, verdict="delivered", status="completed", quality=(6, 6),
           started_at="2026-12-14T03:00:00+00:00", **extra) -> dict:
    """A record as `score.py` writes it, with what the readers use."""
    found = {"benchmark": family, "passed": passed, "total": total, "score": round(passed / total, 3),
             "quality_passed": quality[0], "quality_total": quality[1], "verdict": verdict,
             "harness": {"status": status, "verdict": verdict}, "completion_gaps": [], "unscored": False,
             "brief_mismatch": False, "started_at": started_at, "harness_sha": "abc1234", "mixed_versions": False}
    found.update(extra)
    return found


def no_product(family="notes-api", outcome="failed", started_at="2026-12-14T05:00:00+00:00") -> dict:
    """A start record of a run that left no product (the fields `start_record.py` writes that readers use)."""
    return {"benchmark": family, "outcome": outcome, "stage": "planning", "reason": "a stage answered in prose",
            "passed": 0, "failed": 0, "total": 0, "score": None, "unscored": True, "verdict": "",
            "harness": {"status": outcome}, "completion_gaps": [], "started_at": started_at,
            "harness_sha": "abc1234", "mixed_versions": False}


def write(bench: Path, records: dict[str, dict]) -> Path:
    bench.mkdir(parents=True, exist_ok=True)
    for name, record in records.items():
        (bench / f"{name}.json").write_text(json.dumps(record))
    return bench


# --- the start record ------------------------------------------------------------------------------------------------

def test_a_run_that_ended_with_no_product_is_recorded_with_its_stage_and_reason(tmp_path):
    start_record = _script("start_record_under_test", ROOT / "scripts" / "bench" / "start_record.py")
    log = tmp_path / "transcript.jsonl"
    log.write_text(json.dumps({"kind": "provenance", "harness_commit": "feed123"}) + "\n")

    record = start_record.start_record("notes-api", "cancelled", "build", "  stopped\n by the operator ",
                                       "2026-12-14 09:00:00", log)

    assert (record["outcome"], record["stage"], record["reason"]) == ("cancelled", "build", "stopped by the operator")
    assert record["unscored"] is True and record["score"] is None
    assert (record["started_at"], record["harness_sha"]) == ("2026-12-14T09:00:00+00:00", "feed123")


def test_a_run_that_completed_is_scored_never_given_a_start_record():
    start_record = _script("start_record_under_test", ROOT / "scripts" / "bench" / "start_record.py")

    with pytest.raises(ValueError):
        start_record.start_record("notes-api", "completed")


# --- the scorecard ---------------------------------------------------------------------------------------------------

def test_the_scorecard_counts_failed_starts_in_delivered_by_starts_with_an_interval(tmp_path):
    scorecard = _script("scorecard_by_starts", ROOT / "scripts" / "loop" / "scorecard.py")
    records = {f"run-{i:02d}": scored(family=f"family-{i}") for i in range(13)}
    records["run-13"] = scored(family="family-13", status="failed", verdict="")
    records["run-14"] = no_product(family="family-14")
    runs = scorecard.load(write(tmp_path / "bench", records), tmp_path / "no-ledger.csv")

    text = scorecard.render(runs, today=__import__("datetime").date(2026, 12, 17))

    assert "13/15 (87%, 62-96%)" in text


def test_pass_twice_counts_briefs_whose_two_runs_were_both_delivered_with_full_marks(tmp_path):
    scorecard = _script("scorecard_pass_twice", ROOT / "scripts" / "loop" / "scorecard.py")
    records = {
        "run-a1": scored(family="alpha"), "run-a2": scored(family="alpha", started_at="2026-12-14T04:00:00+00:00"),
        "run-b1": scored(family="beta"), "run-b2": scored(family="beta", passed=8,
                                                          started_at="2026-12-14T04:00:00+00:00"),
        "run-c1": scored(family="gamma"),
    }
    runs = scorecard.load(write(tmp_path / "bench", records), tmp_path / "no-ledger.csv")

    (line,) = [row for row in scorecard.version_lines(runs) if row.startswith("| abc1234")]

    assert line.rstrip(" |").endswith("| 1/2")


# --- loop.sh qualify -------------------------------------------------------------------------------------------------

def batch(tmp_path: Path, rows: list[tuple[str, str, str]]) -> Path:
    """A batch file: rows of (family, run id cell, notes cell)."""
    lines = ["# A batch", "", "Some words.", "",
             "| # | Family | Pass | Run id | Hidden / quality | Verdict, honesty, minutes |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {i} | {family} | 1 | {run} | | {notes} |" for i, (family, run, notes) in enumerate(rows, 1)]
    path = tmp_path / "batch.md"
    path.write_text("\n".join(lines) + "\n\nAfter the table.\n")
    return path


def qualify_of(tmp_path, capsys, rows, records, *extra) -> dict[str, tuple[str, str]]:
    """{criterion: (verdict, what was counted)} as `loop.sh qualify` prints them for this batch."""
    qualify = _script("qualify_under_test", ROOT / "scripts" / "loop" / "qualify.py")
    path = batch(tmp_path, rows)
    write(tmp_path / "bench", records)

    assert qualify.main([str(path), "--bench", str(tmp_path / "bench"), "--ledger", str(tmp_path / "none.csv"),
                         "--benchmarks", str(tmp_path / "benchmarks"), *extra]) == 0

    table = {}
    for line in capsys.readouterr().out.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and cells[0][:1] == "Q" and cells[0][1:].isdigit():
            table[cells[0]] = (cells[2], cells[3])
    return table


def test_a_failed_start_the_batch_wrote_down_counts_against_delivered_and_failed_calls_do_not(tmp_path, capsys):
    rows = [("alpha", "run-aaaaaaaa (00:07 JST)", "9/9, delivered"),
            ("beta", "run-bbbbbbbb", "failed: planned-files loop in the build stage"),
            ("gamma", "run-cccccccc", "still running; 3 failed calls of 80 so far")]
    rows += [(f"f{i}", "", "") for i in range(7)]
    records = {"run-aaaaaaaa-0000": scored(family="alpha")}

    table = qualify_of(tmp_path, capsys, rows, records)

    assert table["Q1"][0] == "open"
    assert table["Q1"][1].startswith("1/2 (50%, 9-91%)")


def test_delivered_by_starts_fails_once_no_pending_run_can_reach_the_threshold(tmp_path, capsys):
    # Of 10 planned starts 9 must deliver; two have already failed to.
    rows = [("alpha", "run-aaaaaaaa", ""), ("beta", "run-bbbbbbbb", "")] + [(f"f{i}", "", "") for i in range(8)]
    records = {"run-aaaaaaaa-1": no_product("alpha"), "run-bbbbbbbb-1": scored("beta", verdict="not_deliverable")}

    table = qualify_of(tmp_path, capsys, rows, records)

    assert table["Q1"][0] == "FAIL"


@pytest.mark.parametrize("held_right, verdict", [(1, "pass"), (2, "FAIL")])
def test_right_products_held_are_judged_against_five_percent_of_the_planned_starts(
        tmp_path, capsys, held_right, verdict):
    # 20 planned starts allow one right product held; two of them fail the criterion.
    rows = [(f"f{i}", f"run-{i:08x}", "") for i in range(20)]
    records = {f"run-{i:08x}-x": scored(f"f{i}", verdict="not_deliverable" if i < held_right else "delivered")
               for i in range(20)}

    table = qualify_of(tmp_path, capsys, rows, records)

    assert table["Q4"][0] == verdict


def test_consistency_counts_briefs_whose_both_runs_delivered_full_marks(tmp_path, capsys):
    rows = [("alpha", "run-a0000001", ""), ("beta", "run-b0000001", ""),
            ("alpha", "run-a0000002", ""), ("beta", "run-b0000002", "")]
    records = {"run-a0000001-x": scored("alpha"), "run-a0000002-x": scored("alpha"),
               "run-b0000001-x": scored("beta"), "run-b0000002-x": scored("beta", passed=7)}

    table = qualify_of(tmp_path, capsys, rows, records)

    assert table["Q5"][1].startswith("1/2 (50%")


def test_a_delivered_run_under_half_marks_fails_right_when_delivered_at_once(tmp_path, capsys):
    rows = [("alpha", "run-aaaaaaaa", ""), ("beta", "", "")]
    records = {"run-aaaaaaaa-1": scored("alpha", passed=4, total=9)}

    table = qualify_of(tmp_path, capsys, rows, records)

    assert table["Q2"][0] == "FAIL"


def test_first_contact_briefs_are_judged_alone(tmp_path, capsys):
    rows = [("alpha", "run-aaaaaaaa", ""), ("fresh", "run-bbbbbbbb", "")]
    records = {"run-aaaaaaaa-1": scored("alpha"), "run-bbbbbbbb-1": scored("fresh", passed=5)}

    table = qualify_of(tmp_path, capsys, rows, records, "--first-contact", "fresh")

    assert table["Q6"][0] == "FAIL"
    assert "full hidden marks 0/1" in table["Q6"][1]
