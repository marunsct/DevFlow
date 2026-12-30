"""The score counts the verdict's errors its flags left out (frozen-week review, item 11).

Measured over the frozen week's 317 scored runs: 19 of the 32 failed runs passed every hidden test - a product the
person never received - and nothing counted them; 14 finished runs lost only capability tests under a delivered verdict
and read "ok"; and 3 of the 18 silent losses had a completion gap that told the reader of the lost behaviour, yet were
counted with the 15 that told nothing.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "scripts" / "bench"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"bench_{name}_uncounted", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


score = _load("score")
report = _load("report")


def _stored(status: str = "completed", verdict: str = "delivered", hidden=(("test_create", "passed"),),
            capability=(), gaps=(), **extra) -> dict:
    tests = [{"name": n, "outcome": o, "message": ""} for n, o in hidden]
    passed = sum(o == "passed" for _, o in hidden)
    harness = {"status": status, **({"verdict": verdict} if status == "completed" else {})}
    return {"benchmark": "a-family", "passed": passed, "total": len(tests), "score": round(passed / len(tests), 3),
            "tests": tests, "quality_tests": [],
            "capability_tests": [{"name": n, "outcome": o, "message": m} for n, o, m in capability],
            "harness": harness, "verdict": verdict if status == "completed" else "", "unscored": False,
            "brief_mismatch": False, "completion_gaps": list(gaps), **extra}


def test_a_failed_run_whose_product_passes_every_hidden_test_is_counted(tmp_path, monkeypatch):
    product = tmp_path / "lib"
    (product / "kit").mkdir(parents=True)
    (product / "kit" / "__init__.py").write_text("ANSWER = 42\n")
    bench = tmp_path / "bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}))
    (bench / "hidden" / "test_kit.py").write_text("import kit\n\n\ndef test_the_package_answers():\n    assert kit.ANSWER == 42\n")
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))

    result = score.score(product, bench, tmp_path / "out.json", status="failed")

    assert result["score"] == 1.0
    assert json.loads((tmp_path / "out.json").read_text())["failed_with_full_marks"] is True


def test_a_capability_loss_under_a_delivered_verdict_is_counted_apart_from_silent_losses():
    lost = _stored(capability=(("test_a_refused_write_keeps_the_store", "failed", "assert 0 == 1"),
                               ("test_a_listing", "passed", "")))

    row = report.summarise([lost, _stored()])["a-family"]

    assert row["capability_lost_under_delivered"] == 1
    assert row["silent_losses"] == 0


def test_a_capability_test_the_rig_could_not_point_at_the_product_is_no_loss():
    missed = _stored(capability=(("test_a_listing", "failed", "rig could not find the listing route"),))

    assert report.summarise([missed])["a-family"]["capability_lost_under_delivered"] == 0


def test_a_failed_run_that_lost_a_hidden_test_is_not_counted_as_full_marks():
    row = report.summarise([_stored("failed", hidden=(("test_create", "passed"), ("test_list", "failed")))])["a-family"]

    assert row["failed_with_full_marks"] == 0


HIDDEN = (("test_lower_and_mixed_case_numerals_are_read", "failed"), ("test_numerals_are_written", "passed"),
          ("test_zero_is_refused", "passed"))


def test_a_silent_loss_whose_behaviour_a_gap_told_the_reader_of_is_counted_as_named():
    told = ("A review finding filtered below its severity is still open at release: `_fold` is not a pure case fold; "
            "mixed and lower spellings are read wrong")

    row = report.summarise([_stored(hidden=HIDDEN, gaps=(told,))])["a-family"]

    assert row["silent_losses"] == 1 and row["silent_losses_named"] == 1


def test_the_same_words_in_a_note_about_the_suite_tell_the_reader_nothing_of_the_product():
    note = "The suite was locked with this still open: no test feeds mixed or lower case spellings to be read"

    row = report.summarise([_stored(hidden=HIDDEN, gaps=(note,))])["a-family"]

    assert row["silent_losses"] == 1 and row["silent_losses_named"] == 0


def test_a_gap_holding_only_some_of_the_lost_behaviour_s_words_does_not_name_it():
    partly = "Assumed at intake where the brief does not say: are lower case numerals read? -> nothing added"

    row = report.summarise([_stored(hidden=HIDDEN, gaps=(partly,))])["a-family"]

    assert row["silent_losses_named"] == 0
