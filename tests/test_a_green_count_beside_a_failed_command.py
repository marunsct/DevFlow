"""A test command that exited non-zero has not produced a green suite.

A composite test command (`npm test` chaining two runners) has its counts read from the first runner's summary line;
when a later runner fails, the ledger records a green count beside a non-zero exit code. Measured on one completed
run: five ledger entries read `npm test  tests=27 passed=27 failed=0 returncode=1`, and the gate, reading `failed`
alone, was silent on all five. The gate and the summary must read the same ledger entry, and an entry with no exit
code recorded is not evidence of failure (older entries predate the field).
"""

from __future__ import annotations

import json

import pytest

from app.agents.sprint_summary import a_suite_that_did_not_pass, count_test_cases, last_test_run
from app.graph.workflow import _a_red_suite_the_review_called_green
from app.tools.sandbox import read_execution_ledger


class _Repository:
    def __init__(self, root: str) -> None:
        self.root_path = root


@pytest.fixture
def a_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    root = tmp_path / "workspace-run-a000000b-0000-0000"
    root.mkdir()

    from app.tools.sandbox import _ledger_path

    path = _ledger_path(str(root))
    path.parent.mkdir(parents=True, exist_ok=True)

    def _write(*entries: dict) -> dict:
        path.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n")
        return {"repository": _Repository(str(root)), "sprint_attempts": []}

    return _write


#: One run's own entry, verbatim in every field that matters.
THE_FALSE_GREEN = {
    "at": "2026-09-27T02:44:35.427416+00:00",
    "role": "testing_specialist",
    "command": ["npm", "test"],
    "working_directory": "task-manager",
    "returncode": 1,
    "passed": 27,
    "failed": 0,
    "tests": 27,
}


def test_green_counts_beside_a_failed_exit_are_refused_and_explained(a_ledger):
    message = _a_red_suite_the_review_called_green(a_ledger(THE_FALSE_GREEN))

    assert message.startswith("MUST FIX")
    assert "command this sprint's suite is measured by failed" in message and "exited 1" in message
    # Otherwise the lead is asked to reconcile two numbers with no account.
    assert "chains runners" in message and "first" in message


@pytest.mark.parametrize("entries", [
    pytest.param([{**THE_FALSE_GREEN, "returncode": 0}], id="a passing command"),
    pytest.param([{k: v for k, v in THE_FALSE_GREEN.items() if k != "returncode"}], id="no exit code recorded"),
    pytest.param([{**THE_FALSE_GREEN, "returncode": None}], id="a null exit code"),
    pytest.param([THE_FALSE_GREEN, {**THE_FALSE_GREEN, "at": "2026-09-27T02:47:36+00:00", "returncode": 0}],
                 id="a later passing run settles it"),
    pytest.param([{"at": "2026-09-27T02:00:00+00:00", "command": ["npm", "install"], "returncode": 1}],
                 id="a failed command that is not a test run"),
])
def test_the_gate_stays_silent_without_a_failed_test_command(a_ledger, entries):
    assert _a_red_suite_the_review_called_green(a_ledger(*entries)) == ""


def test_the_gate_and_the_summary_read_the_same_last_entry(a_ledger):
    """Two searches for "the last test run" is how they start disagreeing; the summary prints only the counts."""
    state = a_ledger({**THE_FALSE_GREEN, "at": "2026-09-27T02:00:00+00:00", "returncode": 0}, THE_FALSE_GREEN)
    entries = read_execution_ledger(state["repository"].root_path, limit=1000)

    assert last_test_run(entries)["at"] == THE_FALSE_GREEN["at"]
    assert count_test_cases(entries) == {"tests": 27, "passed": 27, "failed": 0}


@pytest.mark.parametrize("entry, did_not_pass", [
    ({"failed": 6, "returncode": 0}, True),
    ({"failed": 0, "returncode": 1}, True),
    ({"failed": 0, "returncode": 0}, False),
    ({"failed": 0}, False),
    (None, False),
])
def test_a_suite_did_not_pass_on_failed_cases_or_a_failed_exit(entry, did_not_pass):
    assert bool(a_suite_that_did_not_pass(entry)) is did_not_pass
