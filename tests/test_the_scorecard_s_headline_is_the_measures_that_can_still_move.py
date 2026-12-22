"""The scorecard leads with the measures that can still move, each with its interval (combined plan 2026-12-22, item 1).

Measured: full hidden marks sat at 86-95% every week for eight weeks while the measures that describe the product did
not move and were never tracked: a clean delivery (a plain `delivered` verdict with every hidden and quality test
passing) was 47% of runs, the locked suite caught 0.65 of deliberate changes, 42% of raised defects were fixed and
second-pass minutes doubled. These are the arms' headline measures; the scorecard prints them per week and per arm,
with rig misses counted apart.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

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


scorecard = _script("scorecard", ROOT / "scripts" / "loop" / "scorecard.py")

RIG = "Failed: rig could not find the package 'thing': it does not import"


def scored(passed=9, total=9, verdict="delivered", quality=(6, 6), tests=None) -> dict:
    found = {"benchmark": "some-api", "passed": passed, "total": total, "score": round(passed / total, 3),
             "quality_passed": quality[0], "quality_total": quality[1], "verdict": verdict,
             "harness": {"status": "completed", "verdict": verdict}, "completion_gaps": [], "unscored": False,
             "brief_mismatch": False, "started_at": "2026-12-23T03:00:00+00:00", "harness_sha": "abc1234",
             "mixed_versions": False}
    if tests is not None:
        found["tests"] = tests
    return found


def batch(tmp_path: Path) -> tuple[Path, Path]:
    """Four runs of one week: two clean deliveries (one with the arm switch on), one delivered with an edge lost, one
    rig miss."""
    records = {
        "run-clean-on": scored(),
        "run-clean-off": scored(),
        "run-edge-lost": scored(quality=(5, 6)),
        "run-rig-miss": scored(passed=0, total=2, tests=[{"name": f"t{i}", "outcome": "failed", "message": RIG}
                                                         for i in range(2)]),
    }
    bench = tmp_path / "bench"
    bench.mkdir()
    for name, record in records.items():
        (bench / f"{name}.json").write_text(json.dumps(record))
    ledger = tmp_path / "ledger.csv"
    rows = [
        {"run": "run-clean-on", "switches_on": "ARM_SWITCH OTHER", "mutation_score": "0.6", "mutation_conclusive": "10",
         "defects_raised": "4", "defects_fixed": "2", "second_pass_minutes": "10"},
        {"run": "run-clean-off", "switches_on": "OTHER", "mutation_score": "0.8", "mutation_conclusive": "12",
         "defects_raised": "1", "defects_fixed": "1", "second_pass_minutes": "20"},
        # Three conclusive changes: thin, left out of the mean.
        {"run": "run-edge-lost", "switches_on": "OTHER", "mutation_score": "0.0", "mutation_conclusive": "3",
         "defects_raised": "0", "defects_fixed": "0", "second_pass_minutes": "30"},
        {"run": "run-rig-miss", "switches_on": "OTHER", "mutation_score": "", "mutation_conclusive": "",
         "defects_raised": "", "defects_fixed": "", "second_pass_minutes": ""},
    ]
    with ledger.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return bench, ledger


def _row(text: str, first_cell: str) -> list[str]:
    line = next(line for line in text.splitlines() if line.startswith(f"| {first_cell} |"))
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_the_week_s_headline_counts_clean_deliveries_and_rig_misses_apart(tmp_path):
    bench, ledger = batch(tmp_path)

    text = scorecard.render(scorecard.load(bench, ledger), date(2026, 12, 24))

    week, runs, clean, mutation, closed, second_pass, rig_misses = _row(text, "2026-12-22")
    assert runs == "4"
    assert clean.startswith("67% (") and clean.endswith("n=3)")
    assert mutation.startswith("0.70 (") and mutation.endswith("n=2)")
    assert closed.startswith("60% (") and closed.endswith("n=2)")
    assert second_pass.startswith("20 (") and second_pass.endswith("n=3)")
    assert rig_misses == "1"


def test_each_arm_switch_is_shown_on_and_off(tmp_path):
    bench, ledger = batch(tmp_path)

    text = scorecard.render(scorecard.load(bench, ledger), date(2026, 12, 24), arms=("ARM_SWITCH",))

    on = _row(text, "`ARM_SWITCH`")
    assert on[1:4] == ["on", "1", "100% (21%-100%, n=1)"]
    off = [line for line in text.splitlines() if line.startswith("| `ARM_SWITCH` | off |")]
    assert off and "| 3 |" in off[0]
