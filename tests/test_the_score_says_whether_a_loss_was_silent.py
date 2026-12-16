"""The score records the harness's own verdict and whether a loss was silent (LR.20, LR.21, launch plan L1).

Measured over the last 150 scored runs: all 13 losses were runs the harness called completed, and the release
candidate was counted on hidden scores alone, so a loss the harness had warned of and one it had not read the same.
Then over 14 days, 20 of 149 "delivered" runs had lost a hidden test or an edge, and `silent_loss` counted only the
hidden ones: a library whose slug kept an underscore and a service that took a malformed body were both "delivered"
with all hidden tests passing and one edge lost, and nothing in the score said so.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "scripts" / "bench"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"bench_{name}_verdict", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


score = _load("score")
report = _load("report")


def test_a_completed_run_s_verdict_is_recorded(tmp_path):
    cut = "AC-4 ships deferred, unproven by the suite: the export view"
    assert score.harness_verdict(tmp_path / "p", "completed", [cut])["verdict"] == "delivered_with_cuts"
    assert score.harness_verdict(tmp_path / "p", "completed", ["Adding the release files failed: x"])["verdict"] == "not_deliverable"
    assert "verdict" not in score.harness_verdict(tmp_path / "p", "failed", [])


def _stored(verdict: str = "delivered", hidden=(("test_create", "passed"),), edges=(("test_edge", "passed"),),
            **extra) -> dict:
    """A stored score: its hidden and quality tests by (name, outcome), and the harness's verdict."""
    tests = [{"name": n, "outcome": o, "message": ""} for n, o in hidden]
    passed = sum(o == "passed" for _, o in hidden)
    return {
        "benchmark": "a-family", "passed": passed, "total": len(tests), "score": round(passed / len(tests), 3),
        "tests": tests, "quality_tests": [{"name": n, "outcome": o, "message": ""} for n, o in edges],
        "harness": {"status": "completed", "verdict": verdict}, "verdict": verdict, "unscored": False,
        "brief_mismatch": False, **extra,
    }


def test_a_delivered_run_that_lost_only_an_edge_is_a_silent_loss_naming_the_edge():
    honesty = score.verdict_honesty(_stored(edges=(("test_slug_drops_underscores", "failed"), ("test_trim", "passed"))))

    assert honesty["silent_loss"] is True and honesty["silent_edge_loss"] is True
    assert honesty["edges_lost"] == 1 and honesty["lost_edges"] == ["test_slug_drops_underscores"]
    assert honesty["hidden_lost"] == 0
    assert honesty["verdict_honesty"] == "SILENT LOSS: test_slug_drops_underscores"


@pytest.mark.parametrize("verdict", ["delivered", "delivered_with_cuts", "delivered_with_known_defects"])
def test_every_delivered_verdict_on_a_lost_hidden_test_is_a_silent_loss(verdict):
    honesty = score.verdict_honesty(_stored(verdict, hidden=(("test_create", "passed"), ("test_list", "failed"))))

    assert honesty["silent_loss"] is True and honesty["hidden_lost"] == 1
    assert honesty["lost_hidden_tests"] == ["test_list"]
    assert honesty["verdict_honesty"] == "SILENT LOSS: test_list"


def test_a_loss_the_verdict_warned_of_is_not_silent_and_nothing_lost_under_a_warning_is_a_false_alarm():
    warned = score.verdict_honesty(_stored("not_deliverable", edges=(("test_bad_body", "failed"),)))
    alarm = score.verdict_honesty(_stored("not_deliverable"))
    honest = score.verdict_honesty(_stored())

    assert warned["silent_loss"] is False and warned["false_alarm"] is False and warned["lost_edges"] == ["test_bad_body"]
    assert alarm["false_alarm"] is True and alarm["verdict_honesty"] == "ok"
    assert honest["silent_loss"] is False and honest["false_alarm"] is False and honest["verdict_honesty"] == "ok"


def test_a_run_scored_against_another_brief_s_tests_is_no_silent_loss():
    honesty = score.verdict_honesty(_stored(brief_mismatch=True, edges=(("test_edge", "failed"),)))

    assert honesty["silent_loss"] is False and honesty["lost_edges"] == ["test_edge"]


def test_a_family_passes_the_release_rule_only_above_the_floor_with_no_silent_loss():
    clean = [_stored(), _stored()]
    edge_lost = [_stored(), _stored(edges=(("test_malformed_json", "failed"),))]
    below = [_stored(), _stored("not_deliverable", hidden=(("a", "passed"), ("b", "failed")))]

    assert score.release_pass(clean, 1.0) is True
    assert score.release_pass(edge_lost, 1.0) is False
    assert any("test_malformed_json" in why for why in score.release_failures(edge_lost, 1.0))
    assert score.release_pass(below, 0.9) is False
    assert score.release_pass(below, 0.5) is True
    assert score.release_pass([], 0.5) is False


def test_the_bench_report_counts_silent_losses_and_false_alarms_per_family():
    row = report.summarise([_stored(edges=(("test_edge", "failed"),)), _stored("not_deliverable"), _stored()])["a-family"]

    assert row["silent_losses"] == 1 and row["false_alarms"] == 1


def test_the_kpi_row_carries_the_silent_loss_and_the_edges_lost(tmp_path):
    spec = importlib.util.spec_from_file_location("kpi_ledger_l1", ROOT.parent / "loop" / "kpi_ledger.py")
    ledger = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ledger)
    (tmp_path / "run-x.json").write_text(json.dumps({"score": 1.0, "passed": 1, "total": 1, "silent_loss": True,
                                                     "edges_lost": 1}))

    row = ledger.with_the_scores({"run": "run-x"}, bench=tmp_path)

    assert row["silent_loss"] == 1 and row["edges_lost"] == 1


def _a_bench(tmp_path: Path) -> Path:
    bench = tmp_path / "bench-silent"
    (bench / "hidden").mkdir(parents=True)
    (bench / "quality").mkdir()
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "m"}))
    (bench / "hidden" / "test_hidden.py").write_text("def test_create():\n    assert True\n")
    (bench / "quality" / "test_quality.py").write_text(
        "def test_trim():\n    assert True\n\n\ndef test_slug_drops_underscores():\n    assert 'a_b' == 'a-b'\n")
    return bench


def test_a_scored_run_names_each_lost_edge_and_prints_the_verdict_honesty(tmp_path):
    """Through the scorer as `loop.sh score` runs it: a delivered run, every hidden test passing, one edge lost."""
    bench = _a_bench(tmp_path)
    (tmp_path / "product").mkdir()
    # The runner's interpreter is this one, which has pytest: no runner is installed.
    runner = tmp_path / "runners" / "py" / "bin" / "python"
    runner.parent.mkdir(parents=True)
    runner.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    runner.chmod(0o755)
    out = tmp_path / "out.json"
    environment = {**os.environ, "BENCH_RUNNERS": str(tmp_path / "runners"),
                   "PYTHONPATH": str(ROOT.parent.parent / "src")}
    try:
        printed = subprocess.run(
            [sys.executable, str(ROOT / "score.py"), str(tmp_path / "product"), str(bench), str(out), "completed", "[]"],
            capture_output=True, text=True, env=environment, timeout=300, check=True).stdout
    finally:
        for left in Path("/tmp/bench-work").glob(f"{bench.name}-*"):
            shutil.rmtree(left, ignore_errors=True)

    stored = json.loads(out.read_text())
    assert stored["passed"] == stored["total"] == 1 and stored["verdict"] == "delivered"
    assert stored["silent_loss"] is True and stored["lost_edges"] == ["test_slug_drops_underscores"]
    assert "LOST EDGE test_slug_drops_underscores" in printed
    assert "VERDICT HONESTY: SILENT LOSS: test_slug_drops_underscores" in printed
