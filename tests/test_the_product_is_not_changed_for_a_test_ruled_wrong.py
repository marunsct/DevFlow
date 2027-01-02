"""The product is not changed to pass a locked test ruled wrong, and no fix is put back for breaking one (LF.2470).

Measured on one run: a dispute ruled a locked test wrong, past its cap, so it stayed locked. Four minutes later a fixer
made the product drop records to pass it; the review's fix for that was put back for breaking the same test, and the
product shipped losing them. A repair had corrected the test in passing, and the correction was put back three times
with nobody told.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

import the_fix_stage
from a_locked_suite import locked, measured, ran, sent_for_repair
from the_fix_stage import a_defect, a_state

from app import ci
from app.acceptance import suite
from app.graph import acceptance_nodes, engineering, last_try_on_deferred, locked_test_judged_first, workflow

WRONG, RIGHT = "test_ac1_report_lists_names", "test_ac2_report_totals"
SUITE = (f"def {WRONG}(report):\n    assert report('may') == ['B']\n\n\n"
         f"def {RIGHT}(report):\n    assert report('may').total == 3\n")


def _ruled_wrong(root, outcomes, name=WRONG):
    folder = locked(root, {"test_report.py": SUITE}, outcomes)
    suite.defer(root, {"AC-1": f"{suite.JUDGED_A_FAULTY_TEST}: `{name}`"})
    suite.record_judged_unpassable(root, {"AC-1": [name]})
    return folder


# --- a fix that breaks it ---------------------------------------------------------------------------------------------


def _after_a_fix(monkeypatch, root, broke: list[str]):
    names = [WRONG, RIGHT]
    before = ci.Snapshot(label="latest", acceptance={f"test_report.py › {n}": "passed" for n in names}, acceptance_ran=True)
    after = ci.Snapshot(label="after", acceptance={
        f"test_report.py › {n}": "failed" if n in broke else "passed" for n in names}, acceptance_ran=True)
    monkeypatch.setattr(engineering, "ci_applies", lambda _: True)
    monkeypatch.setattr(ci, "load", lambda *_: before)
    monkeypatch.setattr(ci, "take", lambda *_: after)
    reverted = []
    monkeypatch.setattr(ci, "revert_to", lambda _, base: reverted.append(base) or True)
    return engineering.after_a_fix(str(root), "abc", "defect_fix_1_0", "the report loses records"), reverted


def test_a_fix_that_breaks_only_a_test_ruled_wrong_is_kept(tmp_path, monkeypatch):
    _ruled_wrong(tmp_path, {WRONG: "passed", RIGHT: "passed"})

    assert _after_a_fix(monkeypatch, tmp_path, [WRONG]) == ([], [])


def test_a_fix_that_breaks_another_locked_test_is_put_back_for_that_one(tmp_path, monkeypatch):
    _ruled_wrong(tmp_path, {WRONG: "passed", RIGHT: "passed"})

    broke, reverted = _after_a_fix(monkeypatch, tmp_path, [WRONG, RIGHT])

    assert broke == [f"acceptance: test_report.py › {RIGHT}"] and reverted == ["abc"]


# --- a defect raised from it ------------------------------------------------------------------------------------------


@pytest.fixture
def no_sandbox(monkeypatch):
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner",
                        lambda root: lambda argv, category, project: {"returncode": 1, "stdout": ""})


RAISED = "[AC-1] The report lists each name - the acceptance suite says this does not work yet."


@pytest.mark.parametrize("side_by_side", [False, True])
def test_a_defect_whose_only_failing_test_was_ruled_wrong_goes_to_no_fixer(tmp_path, no_sandbox, side_by_side):
    _ruled_wrong(tmp_path, {WRONG: "failed", RIGHT: "passed"})
    state = a_state(tmp_path, a_defect(RAISED))

    update, seen = the_fix_stage.run(tmp_path, state, side_by_side=side_by_side)

    assert seen.events == []
    assert update.get("fixes_tried") == ["defect_fix_2_0"] if side_by_side else update["defect_cursor"] == 1


@pytest.mark.parametrize("description", [
    RAISED.replace("AC-1", "AC-2"),
    "The report leaves out a name of the file, [AC-1]",
    f"{RAISED}{workflow.SAME_PROBLEM_ELSEWHERE}- [code review] The report leaves out a name of the file",
], ids=["a test nobody ruled on", "a review's finding on the same criterion", "a review's finding merged with it"])
def test_any_other_defect_goes_to_its_fixer(tmp_path, no_sandbox, description):
    _ruled_wrong(tmp_path, {WRONG: "failed", RIGHT: "failed"})

    _, seen = the_fix_stage.run(tmp_path, a_state(tmp_path, a_defect(description)))

    assert "agent" in seen.events


def test_a_ruling_on_one_case_says_nothing_of_the_others(tmp_path, no_sandbox):
    _ruled_wrong(tmp_path, {f"{WRONG}[a]": "failed", f"{WRONG}[b]": "failed"}, name=f"{WRONG}[a]")

    _, seen = the_fix_stage.run(tmp_path, a_state(tmp_path, a_defect(RAISED)))

    assert "agent" in seen.events


def test_no_last_try_before_release_is_made_at_it(tmp_path, monkeypatch):
    _ruled_wrong(tmp_path, {WRONG: "failed"})
    monkeypatch.setattr(last_try_on_deferred, "enabled", lambda: True)
    monkeypatch.setattr(ci, "commit", lambda *_: "abc")
    asked = []

    last_try_on_deferred.try_them(tmp_path, {}, run_suite=lambda: ran({WRONG: "failed"}),
                                  rewrite=lambda defect: asked.append(defect))

    assert asked == []


# --- a correction nobody asked for ------------------------------------------------------------------------------------


def _corrected_in_passing(root, monkeypatch, outcome):
    folder = locked(root, {"test_report.py": SUITE}, {WRONG: outcome, RIGHT: "failed"})
    sent_for_repair(root, [RIGHT])
    (folder / "test_report.py").write_text(SUITE.replace("['B']", "['A', 'B']").replace("== 3", "== 4"))
    monkeypatch.setattr(suite, "run", lambda *_, **__: ran({WRONG: outcome, RIGHT: "passed"}))
    monkeypatch.setattr(suite, "gaps", lambda *_: [])
    acceptance_nodes._the_repair_measured(root)
    assert "== ['B']" in (folder / "test_report.py").read_text(), "still put back"
    suite.lock(root)
    measured(root, {WRONG: outcome, RIGHT: "passed"})


def test_a_correction_put_back_is_judged_before_a_fixer_is_sent(tmp_path, monkeypatch, no_sandbox):
    _corrected_in_passing(tmp_path, monkeypatch, "failed")

    update, seen = the_fix_stage.run(tmp_path, a_state(
        tmp_path, a_defect(f"[AC-1] {WRONG} fails"), document=SimpleNamespace(text="The report lists every name.")))

    assert seen.events == [] and update["stage"] == "acceptance_dispute"
    assert "assert report('may') == ['A', 'B']" in update["dispute_reason"]


def test_a_passing_test_loosened_in_passing_is_put_back_and_contested_by_nobody(tmp_path, monkeypatch):
    _corrected_in_passing(tmp_path, monkeypatch, "passed")

    assert locked_test_judged_first.contested_at_the_lock(tmp_path, WRONG) == ""
