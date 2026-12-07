"""A review may not report a passing suite over a measured failing one.

Measured on one run's third sprint: the execution ledger recorded `npm test` - the project's own gating command -
eight times in the four minutes before the milestone review, each `tests=21 passed=15 failed=6`, and the review
returned "Executed npm run test successfully; all tests passed ... Status: accepted". `sprint_3_summary.md` went out
saying "Status: Completed" over "Passed: 15, Failed: 6".

A reviewer may accept a sprint with known failures deferred; it may not accept one while reporting the suite passed,
so the remedy names the numbers. The counts come from the runner totals the sandbox reads (no language is named), and
a sprint built in something it cannot parse reports no counts and is not gated.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.graph.workflow import _a_red_suite_the_review_called_green, _the_suite_the_ledger_measured


@pytest.fixture
def a_ledger(tmp_path, monkeypatch):
    """A workspace whose execution ledger this test writes."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    root = tmp_path / "workspace-run-a000000f-0000-0000"
    root.mkdir()

    from app.tools.sandbox import _ledger_path

    path = _ledger_path(str(root))
    path.parent.mkdir(parents=True, exist_ok=True)

    def _write(*entries: dict, attempt_ended_at: str = "") -> dict:
        path.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n")
        attempts = [{"sprint_index": 0, "number": 1, "ended_at": attempt_ended_at}] if attempt_ended_at else []
        return {"repository": SimpleNamespace(root_path=str(root)), "sprint_attempts": attempts}

    return _write


def _a_test_run(at: str, tests: int, passed: int, failed: int) -> dict:
    return {"at": at, "command": ["npm", "test"], "tests": tests, "passed": passed, "failed": failed,
            "returncode": 0 if failed == 0 else 1}


AN_INSTALL = {"at": "2026-09-26T10:20:00+00:00", "command": ["npm", "install"], "returncode": 0}
#: What one run's sprint 3 recorded, four minutes before it was accepted.
THE_MEASUREMENT = _a_test_run("2026-09-26T10:26:56+00:00", 21, 15, 6)
GREEN = _a_test_run("2026-09-26T10:31:00+00:00", 21, 21, 0)


def test_the_sprint_that_was_accepted_is_sent_back_with_the_numbers(a_ledger):
    message = _a_red_suite_the_review_called_green(a_ledger(AN_INSTALL, THE_MEASUREMENT))

    # `MUST FIX` is the prefix the rest of the pipeline routes on; deferring a failure is the honest alternative.
    assert message.startswith("MUST FIX")
    assert "21 case(s)" in message and "15 passed" in message and "6 failed" in message
    assert "blocking finding" in message


@pytest.mark.parametrize("entries", [
    (AN_INSTALL, GREEN),
    (AN_INSTALL, THE_MEASUREMENT, GREEN),
    (AN_INSTALL,),
    (),
], ids=["a passing suite", "a later green run settles it", "a runner that reported no counts", "an empty ledger"])
def test_no_measured_failure_is_not_gated(a_ledger, entries):
    assert _a_red_suite_the_review_called_green(a_ledger(*entries)) == ""


def test_a_workspace_the_gate_cannot_read_does_not_stop_a_run(tmp_path):
    """A gate that cannot read must not fail a sprint that passed everything."""
    gone = {"repository": SimpleNamespace(root_path=str(tmp_path / "gone")), "sprint_attempts": []}

    assert _a_red_suite_the_review_called_green(gone) == ""
    assert _a_red_suite_the_review_called_green({}) == ""


@pytest.mark.parametrize("before, during, blocked", [
    ((21, 15, 6), (21, 21, 0), False),
    ((21, 21, 0), (21, 15, 6), True),
], ids=["an earlier attempt's failure does not block this one", "a failure inside this attempt blocks"])
def test_the_window_is_this_attempt(a_ledger, before, during, blocked):
    """The window opens where the last recorded attempt closed, as the sprint summary counts."""
    state = a_ledger(_a_test_run("2026-09-26T09:00:00+00:00", *before),
                     _a_test_run("2026-09-26T11:00:00+00:00", *during),
                     attempt_ended_at="2026-09-26T10:00:00+00:00")

    assert (_a_red_suite_the_review_called_green(state) != "") is blocked


def test_the_gate_and_the_summary_read_the_same_number(a_ledger):
    """Two readings of one suite is how a report starts contradicting a gate."""
    from app.agents.sprint_summary import count_test_cases
    from app.tools.sandbox import read_execution_ledger

    state = a_ledger(AN_INSTALL, THE_MEASUREMENT)

    measured = _the_suite_the_ledger_measured(state)
    printed = count_test_cases(read_execution_ledger(state["repository"].root_path, limit=1000))

    assert printed == {"tests": 21, "passed": 15, "failed": 6}
    assert {field: measured[field] for field in printed} == printed


def _reviewed(monkeypatch, tmp_path, state: dict, **more):
    from workflow_node_stubs import run_a_milestone_review

    committed: list = []
    seen = run_a_milestone_review(monkeypatch, tmp_path, repository=state["repository"], overrides={
        "app.sprint.record.definition_of_done_gaps": lambda *a, **k: [],
        "app.tools.version_control.commit_milestone": lambda *a, **k: committed.append(k),
    }, **more)
    return seen.update, committed


def test_a_red_suite_never_reaches_the_commit(tmp_path, monkeypatch, a_ledger):
    """`commit_milestone` records the sprint as a state worth returning to, and a red suite must not reach it."""
    update, committed = _reviewed(monkeypatch, tmp_path, a_ledger(AN_INSTALL, THE_MEASUREMENT))

    assert committed == []
    assert update["stage"] == "technical_lead"
    assert any("15 passed" in comment for comment in update["revision_comments"])


def test_a_green_suite_reaches_the_commit(tmp_path, monkeypatch, a_ledger):
    _, committed = _reviewed(monkeypatch, tmp_path, a_ledger(AN_INSTALL, GREEN),
                             sprint_plan=SimpleNamespace(sprints=[1, 2]))

    assert [entry["sprint"] for entry in committed] == [1]


def test_it_is_bounded_by_the_revision_limit(tmp_path, monkeypatch, a_ledger):
    """A suite that cannot be made to pass ends the run, not loops; an ending gets a summary like every other."""
    from app.graph.workflow import MAX_MILESTONE_REVISIONS

    update, _ = _reviewed(monkeypatch, tmp_path, a_ledger(AN_INSTALL, THE_MEASUREMENT),
                          milestone_revision_count=MAX_MILESTONE_REVISIONS - 1)

    assert update["stage"] == "escalation"
    assert "15 passed" in update["escalation"]["error"] and "6 failed" in update["escalation"]["error"]
    [attempt] = update["sprint_attempts"]
    assert attempt["status"] == "Failed"
