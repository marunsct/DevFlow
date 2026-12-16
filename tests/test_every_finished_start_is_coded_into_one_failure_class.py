"""The standing failure taxonomy: every finished start in one class, ranked by cost (Fable review 2026-12-16, C4).

Measured: the loop had a root-cause analysis per run and no ranked view across runs, so it worked the newest case while
"the gate holds a right product" stayed about three times the size of every other class for six weeks. These tests
hold that a fixture batch yields the expected table: each run in the first class that applies, ranked by runs times
severity, failed starts listed with their reason, and pending rows left out.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "loop" / "taxonomy.py"


def _taxonomy():
    sys.path.insert(0, str(SCRIPT.parent))
    try:
        spec = importlib.util.spec_from_file_location("taxonomy_under_test", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(SCRIPT.parent))


def scored(family, passed=9, total=9, verdict="delivered", quality=(6, 6)) -> dict:
    return {"benchmark": family, "passed": passed, "total": total, "score": round(passed / total, 3),
            "quality_passed": quality[0], "quality_total": quality[1], "verdict": verdict,
            "harness": {"status": "completed", "verdict": verdict}, "unscored": False, "brief_mismatch": False,
            "started_at": "2026-12-14T03:00:00+00:00"}


def no_product(family) -> dict:
    return {"benchmark": family, "outcome": "failed", "stage": "planning", "reason": "a stage answered in prose",
            "passed": 0, "total": 0, "score": None, "unscored": True, "verdict": "", "harness": {"status": "failed"},
            "started_at": "2026-12-14T05:00:00+00:00"}


def taxonomy_of(tmp_path, capsys, rows, records) -> tuple[list[list[str]], str]:
    """The printed table's rows as cells, and the whole text."""
    lines = ["| # | Family | Pass | Run id | Hidden / quality | Verdict, honesty, minutes |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {i} | {family} | 1 | {run} | | {notes} |" for i, (family, run, notes) in enumerate(rows, 1)]
    (tmp_path / "batch.md").write_text("\n".join(lines) + "\n")
    (tmp_path / "bench").mkdir()
    for name, record in records.items():
        (tmp_path / "bench" / f"{name}.json").write_text(json.dumps(record))

    assert _taxonomy().main(["--batch", str(tmp_path / "batch.md"), "--bench", str(tmp_path / "bench"),
                             "--ledger", str(tmp_path / "none.csv"), "--benchmarks", str(tmp_path)]) == 0

    text = capsys.readouterr().out
    cells = [[c.strip() for c in line.strip().strip("|").split("|")] for line in text.splitlines()
             if line.startswith("| ") and line[2:3].isdigit()]
    return cells, text


def test_a_fixture_batch_yields_each_class_ranked_by_runs_times_severity(tmp_path, capsys):
    rows = [("a", "run-a0000001", ""), ("b", "run-b0000001", ""), ("c", "run-c0000001", ""),
            ("d", "run-d0000001", ""), ("e", "run-e0000001", ""), ("f", "run-f0000001", ""),
            ("g", "run-a0000002", "failed: the planned files went round in a loop"),
            ("h", "run-b0000002", "disputed: the rig reads one spacing only"), ("i", "run-c0000002", "")]
    records = {
        "run-a0000001-x": scored("a", verdict="not_deliverable"),                 # false hold
        "run-b0000001-x": scored("b", verdict="not_deliverable"),                 # false hold
        "run-c0000001-x": scored("c", verdict="not_deliverable"),                 # false hold
        "run-d0000001-x": scored("d", passed=8),                                  # silent loss
        "run-e0000001-x": scored("e", quality=(5, 6), verdict="delivered_with_known_defects"),  # loss said
        "run-f0000001-x": no_product("f"),                                        # failed start
        "run-b0000002-x": scored("h", passed=8),                                  # rig disputed
        "run-c0000002-x": scored("i"),                                            # clean
    }

    table, _ = taxonomy_of(tmp_path, capsys, rows, records)

    assert [(row[1], row[2], row[5]) for row in table] == [
        ("false hold", "3", "6"), ("failed start", "2", "6"), ("silent loss", "1", "3"),
        ("hidden/quality loss", "1", "1"), ("rig disputed", "1", "1")]


def test_a_failed_start_is_listed_with_its_stage_and_reason_and_a_pending_row_is_left_out(tmp_path, capsys):
    rows = [("a", "run-a0000001", ""), ("b", "run-b0000001", "running")]
    records = {"run-a0000001-x": no_product("a")}

    table, text = taxonomy_of(tmp_path, capsys, rows, records)

    assert [(row[1], row[2]) for row in table] == [("failed start", "1")]
    assert "in planning: a stage answered in prose" in text
    assert "1 finished starts (1 not finished" in text
