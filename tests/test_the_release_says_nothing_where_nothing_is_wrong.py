"""The release lists no sentence that says nothing is wrong, and calls no right product cut for a wrong test.

Measured over one batch of runs: a quarter of every release's sentences said a question was answered "as the brief
states it, nothing added", and the one sentence that named a real loss was read past. Four delivered products passed
every other locked test of a criterion whose one failing case a dispute had ruled wrong, and shipped "with cuts".
"""
from __future__ import annotations

import json

import pytest

from app import completion_verdict
from app.acceptance import suite
from app.acceptance.criteria import number
from app.agents import assumptions
from app.delivery_notes import is_a_finding
from app.graph import delivery


def _assumed(answer: str) -> dict:
    return {"decisions": [{"point": "product_intake", "question": "Is a list paged?", "decision": answer,
                           "rationale": f"{assumptions.MARK}: the brief does not say."}]}


@pytest.mark.parametrize("answer", [
    "as the brief states it, nothing added",
    "As the brief states it; nothing added.",
    "as the brief states, nothing added.",
    'as the brief states it, nothing added (the brief says: "Notes persist across restarts").',
    "The simplest reading that meets the brief; nothing beyond it.",
])
def test_an_assumption_that_adds_nothing_is_not_listed_at_release(monkeypatch, answer):
    monkeypatch.setenv("INTAKE_ASKS_FIRST", "on")

    assert assumptions.at_release(_assumed(answer)) == []


@pytest.mark.parametrize("answer", [
    "20 a page",
    "as the brief states it, nothing added (any other character raises an error)",
    "rounded to two decimal places, as the brief states it, nothing added",
])
def test_an_assumption_that_tells_the_reader_something_is_listed(monkeypatch, answer):
    monkeypatch.setenv("INTAKE_ASKS_FIRST", "on")

    (line,) = assumptions.at_release(_assumed(answer))

    assert line.endswith(answer)


@pytest.mark.parametrize("remark", [
    "AC-8: the item shape is never checked on an item made again after a delete; the two-item list covers it. No change "
    "needed; noted only so the next reader does not assume a gap.",
    "AC-6: the restart test shares one data folder pattern. This is acceptable as written, so no change is required.",
    "AC-2: there is no test of the whole list. The brief leaves it open - noted only so the lock is not read as "
    "covering it.",
])
def test_a_remark_that_asks_for_nothing_is_no_finding(remark):
    assert not is_a_finding(remark)


@pytest.mark.parametrize("remark", [
    "AC-2: no test posts a body that is not an object, so a product that crashes on one passes.",
    "AC-5: no change is needed to the status check, but the test must assert the message as well.",
    "AC-7: no change is required in the product; the test never reads the record back.",
])
def test_a_remark_that_names_a_weakness_stays_a_finding(remark):
    assert is_a_finding(remark)


WRONG = "test_ac1_counts[one word-2]"
ROOT_REASON = "its locked test cannot pass whatever is built: the brief gives 1"


def _a_deferred_criterion(root, tests: dict[str, str], ruled: list[str]):
    """A product whose AC-1 is deferred for the locked tests in `ruled`, its last measurement `tests`."""
    (root / ".project-directory").write_text("words\n")
    suite.save_criteria(root, number("# Brief\n## Features\n- Count the words of a text\n"))
    folder = root / "words" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "test_words.py").write_text(
        "import pytest\n\n\n@pytest.mark.parametrize('text, n', [('one word', 2), ('a b', 2)])\n"
        "def test_ac1_counts(text, n):\n    assert n\n\n\ndef test_ac1_empty():\n    assert True\n")
    suite.defer(root, {"AC-1": ROOT_REASON})
    suite.record_judged_unpassable(root, {"AC-1": ruled})
    (root / suite.RESULT_FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "criteria": {
        "AC-1": {"tests": [{"name": name, "outcome": outcome} for name, outcome in tests.items()]}}}))


def test_a_criterion_whose_only_failing_test_was_ruled_wrong_is_no_cut(tmp_path):
    _a_deferred_criterion(tmp_path, {WRONG: "failed", "test_ac1_counts[a b-2]": "passed", "test_ac1_empty": "passed"},
                          ruled=[WRONG])

    (line,) = delivery.what_the_deferred_criteria_ship_as(tmp_path)

    assert completion_verdict.verdict([line]) == completion_verdict.DELIVERED
    assert "AC-1" in line and WRONG in line


@pytest.mark.parametrize("tests", [
    {WRONG: "failed", "test_ac1_empty": "failed", "test_ac1_counts[a b-2]": "passed"},
    {WRONG: "failed"},
], ids=["another test fails too", "no test of it passes"])
def test_a_criterion_with_a_failure_nobody_ruled_wrong_or_no_proof_at_all_is_still_a_cut(tmp_path, tests):
    _a_deferred_criterion(tmp_path, tests, ruled=[WRONG])

    (line,) = delivery.what_the_deferred_criteria_ship_as(tmp_path)

    assert completion_verdict.verdict([line]) == completion_verdict.DELIVERED_WITH_CUTS
