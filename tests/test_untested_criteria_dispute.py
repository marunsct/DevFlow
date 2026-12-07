"""A locked suite's due criterion with no test is a failure that lets the dispute be held; a suite that did not run,
or a criterion the suite's files name, shows no criterion missing."""
import json
import re
from types import SimpleNamespace

import pytest

from app.acceptance import suite as acceptance_suite
from app.graph import acceptance_nodes, workflow

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def test_the_suite_writer_is_told_a_test_proving_several_criteria_carries_every_one_of_their_ids():
    from app.acceptance import requests

    content = requests.build_author_request(repo_root="/dummy", criteria=[])["messages"][0]["content"]

    [rule] = [line for line in content.split("--- Rules ---")[-1].splitlines() if "proves several criteria" in line]
    assert "carries every one of their ids" in rule
    assert not BANNED.search(rule)


def test_gaps_feedback_suggests_adding_tags(tmp_path):
    """suite.gaps provides actionable feedback suggesting adding the tag to existing tests."""
    from app.acceptance import criteria

    c = criteria.Criterion(id="AC-1", text="Sample feature", source="brief")
    acceptance_suite.save_criteria(tmp_path, [c])

    problems = acceptance_suite.gaps(tmp_path)
    assert len(problems) == 1
    assert "where a test already checks exactly what it says, add its id to that test's name" in problems[0]


def _saved(tmp_path, ran: bool, criteria: dict) -> None:
    path = tmp_path / acceptance_suite.RESULT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ran": ran, "criteria": criteria}))


def _failing(tmp_path, monkeypatch, due):
    monkeypatch.setattr(acceptance_suite, "is_locked", lambda root: True)
    monkeypatch.setattr(acceptance_nodes, "criteria_due", lambda state: due)
    return workflow._the_locked_tests_still_failing({"repository": SimpleNamespace(root_path=str(tmp_path))})


@pytest.mark.parametrize("ran", [False, True], ids=["no-report", "no-results"])
def test_a_suite_that_did_not_run_or_measured_nothing_shows_no_criterion_missing(tmp_path, monkeypatch, ran):
    """No report means every criterion reads "untested": the tests are there, the run is not. Measured live: a dispute
    held 100 ms after a fix was reverted told QA six due criteria had no test, against 25 tests in the suite naming
    them."""
    _saved(tmp_path, ran=ran, criteria={
        "AC-1": {"status": "untested", "text": "Adds", "tests": []},
        "AC-2": {"status": "untested", "text": "Removes", "tests": []},
    })

    assert _failing(tmp_path, monkeypatch, ["AC-1", "AC-2"]) == []


def test_a_suite_that_ran_still_shows_a_criterion_with_no_test(tmp_path, monkeypatch):
    _saved(tmp_path, ran=True, criteria={
        "AC-1": {"status": "untested", "text": "Adds", "tests": []},
        "AC-2": {"status": "passed", "text": "Lists", "tests": [{"name": "[AC-2] lists", "outcome": "passed"}]},
    })

    assert [name for name, _, _ in _failing(tmp_path, monkeypatch, ["AC-1"])] == ["[AC-1] (missing from locked suite)"]


def test_a_criterion_the_suite_s_files_name_is_never_called_missing(tmp_path, monkeypatch):
    _saved(tmp_path, ran=True, criteria={
        "AC-1": {"status": "untested", "text": "Adds", "tests": []},
        "AC-2": {"status": "passed", "text": "Lists", "tests": [{"name": "[AC-2] lists", "outcome": "passed"}]},
    })
    spec = tmp_path / "auth.spec.js"
    spec.write_text("test('[AC-1] adds an item', async () => {});\n")
    monkeypatch.setattr(acceptance_suite, "suite_files", lambda root: [spec])

    assert _failing(tmp_path, monkeypatch, ["AC-1"]) == []


def test_one_test_carrying_two_criteria_is_one_failure_naming_both(tmp_path, monkeypatch):
    one = {"name": "[AC-1][AC-2] adds then removes", "outcome": "failed", "message": "Timeout waiting for item"}
    _saved(tmp_path, ran=True, criteria={
        "AC-1": {"status": "failed", "text": "Adds", "tests": [one]},
        "AC-2": {"status": "failed", "text": "Removes", "tests": [one]},
    })

    (name, text, message), = _failing(tmp_path, monkeypatch, ["AC-1", "AC-2"])

    assert message.count("Timeout waiting for item") == 1
    assert "AC-1: Adds" in text and "AC-2: Removes" in text
