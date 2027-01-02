"""What a measurement or a later review settled is not sent to a fixer, nor reported as open.

Measured: two defects raised when nothing passed - many tests stopping at a step they share, and errors reported while
the product loads - went to fixers after the suite passed every test, and counted as open when the sprint was planned
again. And on two products a finding that a release was held for was built and accepted by the next milestone review,
and the report still said it was open.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.graph import open_findings_at_release, settled_by_the_suite, workflow
from app.graph.engineering import SAME_PROBLEM_ELSEWHERE
from app.sprint import Defect
from app.sprint.cause import a_failing_test
from app.sprint.record import carried_from, findings_of, with_dispositions

SHARED = "2 acceptance tests across 2 criteria stop at the suite's shared step: it waits for the list"


def _defect(description=SHARED, tests=("AC-1 lists items", "AC-2 adds an item")):
    return Defect(description=description, severity="blocking", reproduction_steps="run the suite",
                  expected_behavior="they pass", actual_behavior="they stop", owner="frontend", found_in_round=0,
                  kind="failing_test" if tests else "", evidence=[a_failing_test(t) for t in tests])


def _measured(root, outcomes, **more):
    (root / ".harness").mkdir(exist_ok=True)
    passed = sum(o == "passed" for o in outcomes.values())
    saved = {"ran": True, "problem": "", "passed": passed, "failed": len(outcomes) - passed,
             "criteria": {name.split()[0]: {"tests": [{"name": name, "outcome": outcome}]}
                          for name, outcome in outcomes.items()}, **more}
    (root / ".harness" / "acceptance-result.json").write_text(json.dumps(saved))


def _closed_at_the_round(root, defect, monkeypatch):
    marked = []
    monkeypatch.setattr(workflow, "mark_defect_fixed", lambda cycle, index, **kw: marked.append(kw) or cycle)
    state = {"repository": SimpleNamespace(root_path=str(root)), "current_sprint_index": 0}
    workflow._closed_by_this_round_s_measurement(state, SimpleNamespace(defects=[defect]), 1)
    return marked


GREEN = {"AC-1 lists items": "passed", "AC-2 adds an item": "passed"}


@pytest.mark.parametrize("defect", [
    _defect(),
    _defect("The product reports errors by itself while it loads, before any test touches it.", tests=()),
], ids=["a step many tests share", "errors at load"])
def test_it_closes_when_what_raised_it_is_measured_gone(tmp_path, monkeypatch, defect):
    _measured(tmp_path, GREEN)

    assert len(_closed_at_the_round(tmp_path, defect, monkeypatch)) == 1


@pytest.mark.parametrize("outcomes, more, defect", [
    ({**GREEN, "AC-2 adds an item": "failed"}, {}, _defect()),
    ({"AC-1 lists items": "passed"}, {}, _defect()),  # one of its tests was not measured
    (GREEN, {"problem": "The suite did not finish"}, _defect()),
    (GREEN, {}, _defect(f"{SHARED}\n{SAME_PROBLEM_ELSEWHERE}\n- the footer is missing")),
    (GREEN, {"runtime_problems": ["a request failed"]},
     _defect(settled_by_the_suite.REPORTS_ERRORS_WHILE_IT_LOADS, tests=())),
], ids=["one still fails", "one not run", "unfinished run", "another finding rides on it", "still reports errors"])
def test_it_stays_open_while_anything_that_raised_it_stands(tmp_path, monkeypatch, outcomes, more, defect):
    _measured(tmp_path, outcomes, **more)

    assert _closed_at_the_round(tmp_path, defect, monkeypatch) == []


def _review(*findings):
    return SimpleNamespace(findings=[SimpleNamespace(severity=severity, description=text, required_remediation="Fix it.")
                                     for severity, text in findings])


HELD = ("major", "A stored record is lost when the service restarts.")


def _after_the_hold(latest):
    """The review that held the release was round 2; the count starts over, and `latest` is round 1 again."""
    found = findings_of(_review(HELD), "milestone", 2) + findings_of(latest, "milestone", 1)
    return {"current_sprint_index": 0, "sprint_attempts": [], "sprint_findings": found, "milestone_review": latest}


def test_a_finding_the_latest_review_no_longer_makes_is_not_open_at_the_release(tmp_path):
    assert open_findings_at_release.at_release(_after_the_hold(_review()), tmp_path) == []


def test_a_finding_the_latest_review_still_makes_is_open_at_the_release_once(tmp_path):
    (line,) = open_findings_at_release.at_release(_after_the_hold(_review(HELD)), tmp_path)

    assert "lost when the service restarts" in line


def test_the_record_and_the_next_sprint_follow_the_latest_review():
    small, other = ("minor", "A label is stale."), ("minor", "A name is unclear.")
    found = (findings_of(_review(HELD, small), "milestone", 2) + findings_of(_review(other), "milestone", 1)
             + findings_of(_review(("minor", "A header is missing.")), "security", 1))

    fates = {f["description"]: f["disposition"]
             for f in with_dispositions(found, completed=True, more_sprints=True, latest=_review(other))}

    assert fates["A stored record is lost when the service restarts."] == "fixed in a revision"
    assert fates["A label is stale."] == "superseded by a later review"
    assert fates["A name is unclear."] == "carried to the next sprint"
    (carried,) = carried_from(found, 1, latest=_review(other))
    assert carried.startswith("A name is unclear.")
