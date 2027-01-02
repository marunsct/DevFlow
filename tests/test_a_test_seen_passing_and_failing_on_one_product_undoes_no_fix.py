"""A locked test that passes and fails on one and the same product undoes no fix, and goes to the judge of the tests.

Measured: a page test read a count once, a moment too early. The harness recorded it as unstable and in the next half
hour undid four fixes whole, and the product half of a fifth, for "breaking" it.
"""
from __future__ import annotations

import re
import subprocess
from types import SimpleNamespace

import pytest

from app import ci
from app.acceptance import junit, seen_both_ways, suite
from app.acceptance.unstable import fingerprint
from app.graph import engineering

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FLAKY, STEADY = "[AC-3] the count stays", "[AC-1] a book is added"


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.email=h@example.com", "-c", "user.name=h", *args],
                   check=True, capture_output=True)


def _result(**outcomes):
    """The suite's result: the steady test and the flaky one, passed unless said otherwise."""
    tests = [junit.TestResult(name=STEADY, outcome=outcomes.get("steady", "passed")),
             junit.TestResult(name=FLAKY, outcome=outcomes.get("flaky", "passed"), message="expected 2, got 1")]
    return suite.AcceptanceResult(ran=True, report=junit.Report(tests=tests, found=True))


@pytest.fixture
def fixed(tmp_path, monkeypatch):
    """`fixed(...)`: a product measured green, then a fix of `app.txt` judged on the suite runs given, in order: each
    what one run says, or a function of the product's text. What it broke, and the product's text after it."""
    (tmp_path / ".gitignore").write_text(".harness/\n")
    (tmp_path / "app.txt").write_text("before\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "before the fix")
    base = ci.head(tmp_path)
    monkeypatch.setattr(engineering, "ci_applies", lambda root: True)
    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    monkeypatch.setattr(ci, "_run_unit", lambda root, runner: ({}, False))

    def run(*measurements, measured_on=None):
        left = list(measurements)
        seen = []

        def suite_run(root, *, runner=None, save=True):
            product = (tmp_path / "app.txt").read_text().strip()
            seen.append(product)
            return _result(**left.pop(0))

        ci.save(tmp_path, ci.Snapshot(label="green", commit=base, acceptance=ci.outcomes_of(_result().report.tests),
                                      acceptance_ran=True,
                                      product=fingerprint(tmp_path) if measured_on is None else measured_on))
        (tmp_path / "app.txt").write_text("after\n")
        monkeypatch.setattr(suite, "run", suite_run)
        broke = engineering.after_a_fix(str(tmp_path), base, "defect_fix_1_0", "a fix")
        return SimpleNamespace(broke=broke, product=(tmp_path / "app.txt").read_text().strip(), measured=seen, root=tmp_path)

    return run


def test_a_fix_is_kept_when_the_test_it_broke_passes_on_a_second_run(fixed):
    done = fixed({"flaky": "failed"}, {})

    assert done.broke == [] and done.product == "after"


def test_a_fix_is_kept_when_the_test_it_broke_fails_on_the_product_before_it_too(fixed):
    done = fixed({"flaky": "failed"}, {"flaky": "failed"}, {"flaky": "failed"})

    assert done.broke == [] and done.product == "after"
    assert done.measured == ["after", "after", "before"]


@pytest.mark.parametrize("measured_on, unstable", [(None, [FLAKY]), ("an earlier product", []), ("", [])],
                         ids=["this product", "the product before a fix nobody measured", "unknown"])
def test_it_is_unstable_only_when_its_pass_was_measured_on_that_same_product(fixed, measured_on, unstable):
    """An earlier fix kept without a measurement may have broken it: then it never passed on the product it fails on."""
    done = fixed({"flaky": "failed"}, {"flaky": "failed"}, {"flaky": "failed"}, measured_on=measured_on)

    assert done.broke == [] and done.product == "after"
    assert seen_both_ways.unstable(done.root, [FLAKY]) == unstable


def test_a_fix_that_breaks_a_test_each_time_and_only_after_it_is_undone(fixed):
    done = fixed({"steady": "failed"}, {"steady": "failed"}, {})

    assert done.broke == [f"acceptance: {STEADY}"] and done.product == "before"


def test_a_test_already_seen_both_ways_undoes_nothing_and_nothing_is_run_again(fixed, tmp_path):
    for outcome in ("passed", "failed"):
        seen_both_ways.noted(tmp_path, _result(flaky=outcome).report.tests, "one product")

    done = fixed({"flaky": "failed"})

    assert done.broke == [] and done.product == "after"


def test_what_else_the_fix_broke_still_undoes_it(fixed, tmp_path):
    for outcome in ("passed", "failed"):
        seen_both_ways.noted(tmp_path, _result(flaky=outcome).report.tests, "one product")

    done = fixed({"flaky": "failed", "steady": "failed"}, {"steady": "failed"}, {})

    assert done.broke == [f"acceptance: {STEADY}"] and done.product == "before"


def test_two_measurements_of_one_product_that_differ_in_many_tests_mark_none():
    before = {f"t{n}": "passed" for n in range(17)}

    assert seen_both_ways.changed_outcome(before, {**before, "t1": "failed"}) == ["t1"]
    assert seen_both_ways.changed_outcome(before, {name: "failed" for name in before}) == []


def _a_measured_product(tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("x = 1\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "measured")
    monkeypatch.setattr(suite, "criteria", lambda root: [SimpleNamespace(id="AC-3", text="The count stays")])
    for outcome in ("passed", "failed"):
        suite._judged(tmp_path, _result(flaky=outcome), True)


def test_the_criterion_it_fails_goes_to_the_judge_of_the_tests_with_both_results(tmp_path, monkeypatch):
    from app.graph import acceptance_nodes, workflow
    from app.sprint import Defect, RemediationCycle

    _a_measured_product(tmp_path, monkeypatch)
    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    monkeypatch.setattr(acceptance_nodes, "passing_since_reported", lambda state, criteria: [])
    monkeypatch.setattr(workflow, "_resolved_by_a_measurement", lambda state, defect, **k: ("", ""))
    monkeypatch.setattr(engineering, "no_longer_underlined", lambda root, description: "")
    monkeypatch.setattr(workflow, "_a_dispute_may_be_held_now", lambda state, also=None: True)
    monkeypatch.setattr(workflow, "_the_defect_s_tests_pass", lambda root, defect: False)
    defect = Defect(description="[AC-3] The count stays", severity="major", reproduction_steps="r",
                    expected_behavior="e", actual_behavior="a", owner="backend", failing_criteria=["AC-3"])

    sent = workflow._closed_if_an_earlier_fix_resolved_it(
        {"repository": SimpleNamespace(root_path=str(tmp_path)), "test_round": 1},
        RemediationCycle(sprint_goal="g", defects=[defect]), 0)

    assert sent is not None and sent["stage"] == "acceptance_dispute"
    assert FLAKY in sent["dispute_reason"] and "expected 2, got 1" in sent["dispute_reason"]
    assert "both passing and failing on one and the same product" in sent["dispute_reason"]


def test_what_the_judge_is_told_uses_none_of_the_banned_words():
    assert not BANNED.search(seen_both_ways.reason([{"name": "n", "how": "h", "said": "s"}]))
