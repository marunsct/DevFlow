"""What a measurement settled is not sent to a fixer, nor counted as open.

Measured: two defects raised when nothing passed - many tests stopping at a step they share, and errors reported while
the product loads - went to fixers after the suite passed every test, and counted as open when the sprint was planned
again.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.graph import settled_by_the_suite, workflow
from app.graph.engineering import SAME_PROBLEM_ELSEWHERE
from app.sprint import Defect
from app.sprint.cause import a_failing_test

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
