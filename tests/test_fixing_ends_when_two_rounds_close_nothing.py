"""A sprint's fixing ends after two fix rounds in a row that close no defect and change no check (LF.2440, behind
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`, off).

Measured over a frozen week of runs: 353 of 826 fix rounds closed no defect, and the runs with ten or more fix stages
passed 41 of 42 of their hidden tests anyway. With the switch on, a sprint whose last two fix rounds closed nothing and
changed no test's or check's outcome is neither sent to a third fix round nor planned again: it goes to the escalation,
with the defects still open named.
"""
from __future__ import annotations

import re
from typing import Any

import pytest

from app.graph import fixing_that_closes_nothing as rule
from app.sprint import start_remediation
from workflow_node_stubs import a_reported_defect, run_a_test_round

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
DEFECT = "[AC-2] Saving a note fails"


def _measured(*outcomes: str, others: str = "passed", problem: str = "") -> dict[str, Any]:
    """The locked suite's last result: AC-2's tests with these outcomes, and AC-1's one test."""
    tests = [{"name": f"saves a note {n}", "outcome": outcome} for n, outcome in enumerate(outcomes)]
    return {"ran": True, "failed": sum(1 for o in outcomes if o == "failed"), "problem": problem,
            "criteria": {"AC-1": {"tests": [{"name": "answers", "outcome": others}]}, "AC-2": {"tests": tests}}}


def _a_sprint(monkeypatch, tmp_path, rounds: list[dict[str, Any]], *, max_attempts: int = 6) -> list[dict[str, Any]]:
    """Test rounds 1, 2, ... of one attempt, each reporting the same defect over the suite's result it is given; the
    fix rounds between them are what the results say they did. Each round's update."""
    remediation = start_remediation("Notes can be saved", max_attempts=max_attempts)
    updates = []
    for number, saved_run in enumerate(rounds, start=1):
        seen = run_a_test_round(monkeypatch, tmp_path, found=[a_reported_defect(DEFECT)], failing_due=["AC-2"],
                                saved_run=saved_run, test_round=number, remediation=remediation)
        updates.append(seen.update)
        remediation = seen.update.get("remediation") or remediation
    return updates


def test_two_fix_rounds_that_change_nothing_end_the_sprint_s_fixing_with_the_open_defect_named(tmp_path, monkeypatch):
    monkeypatch.setenv(rule.NAME, "on")

    *_, third = _a_sprint(monkeypatch, tmp_path, [_measured("failed")] * 3)

    assert third["stage"] == "escalation", "no third fix round and no new plan"
    assert rule.SAID in third["escalation"]["error"]
    assert DEFECT in third["escalation"]["error"].split(rule.SAID, 1)[1], "the open defect is named"


def test_off_two_fix_rounds_that_change_nothing_open_a_third(tmp_path, monkeypatch):
    monkeypatch.setenv(rule.NAME, "off")

    *_, third = _a_sprint(monkeypatch, tmp_path, [_measured("failed")] * 3)

    assert third["stage"] == "defect_remediation"


def test_a_fix_round_that_changed_a_test_s_outcome_is_followed_by_another(tmp_path, monkeypatch):
    monkeypatch.setenv(rule.NAME, "on")

    *_, third = _a_sprint(monkeypatch, tmp_path,
                          [_measured("failed", "failed"), _measured("failed", "passed"), _measured("failed", "passed")])

    assert third["stage"] == "defect_remediation", "only one of the two rounds changed nothing"


def test_an_attempt_out_of_rounds_whose_fixing_closed_nothing_is_not_planned_again(tmp_path, monkeypatch):
    monkeypatch.setenv(rule.NAME, "on")

    *_, third = _a_sprint(monkeypatch, tmp_path, [_measured("failed")] * 3, max_attempts=3)

    assert third["stage"] == "escalation"
    assert rule.SAID in third["escalation"]["error"]


@pytest.mark.parametrize("earlier, closed_now, ended", [
    ([("f", 0, 1), ("f", 0, 2)], 0, True),
    ([("f", 0, 1), ("f", 0, 2)], 1, False),
    ([("f", 0, 1), ("g", 0, 2)], 0, False),
    ([("f", 0, 2)], 0, False),
])
def test_the_two_rounds_before_are_compared_on_closed_defects_and_outcomes(earlier, closed_now, ended):
    history = [{"attempt": "0:0", "round": r, "fingerprint": f, "closed": c} for f, c, r in earlier]

    assert rule.two_rounds_closed_nothing(history, {"attempt": "0:0", "round": 3, "fingerprint": "f",
                                                    "closed": closed_now}) is ended


def test_a_sprint_none_of_whose_tests_ever_passed_is_fixed_again(tmp_path, monkeypatch):
    """Measured: 0 of 10 in three rounds over one missing character, and the run was stopped with no new plan."""
    monkeypatch.setenv(rule.NAME, "on")

    *_, third = _a_sprint(monkeypatch, tmp_path, [_measured("failed", others="failed")] * 3)

    assert third["stage"] == "defect_remediation"


def test_a_product_that_does_not_start_out_of_rounds_is_planned_again(tmp_path, monkeypatch):
    monkeypatch.setenv(rule.NAME, "on")
    down = _measured("failed", others="failed", problem="The product did not start for the acceptance suite")

    *_, last = _a_sprint(monkeypatch, tmp_path, [_measured("failed"), down, down, down], max_attempts=4)

    assert last["stage"] == "technical_lead", "a test passed once, and the product does not start now"


@pytest.mark.parametrize("earlier_attempt, state_before_the_plan, ended", [
    ("0:0", "f", True),
    ("0:0", "g", False),
    ("1:0", "f", False),
])
def test_a_new_plan_that_returns_to_a_state_already_measured_counts_as_closing_nothing(
        earlier_attempt, state_before_the_plan, ended):
    """Measured: four attempts of three rounds closed 1 of 17 defects, and each attempt's count started over."""
    history = [{"attempt": earlier_attempt, "round": 2, "fingerprint": state_before_the_plan, "closed": 3},
               {"attempt": "0:1", "round": 0, "fingerprint": "f", "closed": 0}]

    assert rule.two_rounds_closed_nothing(
        history, {"attempt": "0:1", "round": 1, "fingerprint": "f", "closed": 0}) is ended


def test_a_round_that_measured_nothing_never_ends_the_fixing():
    history = [{"attempt": "0:0", "round": r, "fingerprint": "", "closed": 0} for r in (1, 2)]

    assert not rule.two_rounds_closed_nothing(history, {"attempt": "0:0", "round": 3, "fingerprint": "", "closed": 0})


def test_its_words_use_none_of_the_banned_ones():
    assert not BANNED.search(rule.SAID)
