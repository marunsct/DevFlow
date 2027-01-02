"""The review of the locked suite ends at a round that closed none of the points open before it, and a test that a
finding still open calls wrong is locked contested: judged at its first failure, before any fixer (LF.2579, LF.2580;
behind `SUITE_REVIEW_ENDS_WHEN_NOTHING_CLOSES`).

Measured over 161 small runs: the rounds after the first draft took about 2,000 minutes, 57 suites locked at the fifth
round, and neither the suites nor their wrong tests got better for it. Of 148 tests later ruled wrong, 26 had been
named in a finding at the review, and were locked and sent to fixers all the same.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

import the_acceptance_review as the_review
import the_fix_stage
from the_acceptance_review import A_FAIR_TEST, FAILED, NO_PRODUCT_CAN_PASS, PASSED, a_service_suite, measured, qa_lead, reviewed
from the_fix_stage import a_defect, a_state

from app.acceptance import suite
from app.graph import locked_test_judged_first, suite_gate

SWITCH = "SUITE_REVIEW_ENDS_WHEN_NOTHING_CLOSES"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

TOO_WEAK = "AC-1: the create test only checks the status; it never checks the stored title"
TOO_WEAK_REWORDED = "AC-1: the create test still only checks the status and never checks the stored title"
ANOTHER = "AC-1: nothing tests a create whose body is missing"
FAILS_A_RIGHT_ONE = "[AC-1] creates: this fails on a correct product, which answers 200; the brief fixes no status"
TOO_STRICT = "[AC-1] creates: a correct product that answers the create with 200 would fail; the brief fixes no status"


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setenv("DELIVERY_MODE", "fast")
    monkeypatch.setenv(SWITCH, "on")
    return a_service_suite(tmp_path, A_FAIR_TEST)


def _round(root, number, *findings, result=None, **how):
    """The review of round `number`, the QA lead answering with `findings`: the update it hands on."""
    return reviewed(root, result or measured(PASSED), rounds=number, review=qa_lead(not findings, *findings), **how)[0]


def _locked(root, update):
    return suite.is_locked(root) and update.get("stage") != "acceptance_author"


# --- the end ------------------------------------------------------------------------------------------------------------

def test_a_round_that_closed_none_of_the_open_points_is_the_last(service):
    assert _round(service, 1, TOO_WEAK)["stage"] == "acceptance_author"

    update = _round(service, 2, TOO_WEAK_REWORDED, ANOTHER)

    assert _locked(service, update), "the writers are not sent the same point a second time"
    assert {TOO_WEAK_REWORDED, ANOTHER} <= set(update["acceptance_open_problems"])


def test_a_round_that_closed_one_of_two_points_goes_on(service):
    _round(service, 1, TOO_WEAK, ANOTHER)

    update = _round(service, 2, TOO_WEAK_REWORDED)

    assert update["stage"] == "acceptance_author" and TOO_WEAK_REWORDED in update["acceptance_feedback"]


def test_two_points_of_one_wording_are_not_both_open_while_one_is_left(service):
    _round(service, 1, TOO_WEAK, TOO_WEAK_REWORDED)

    assert _round(service, 2, TOO_WEAK)["stage"] == "acceptance_author"


def test_with_the_switch_off_the_same_point_goes_back_as_before(service, monkeypatch):
    monkeypatch.setenv(SWITCH, "off")
    _round(service, 1, TOO_WEAK)

    update = _round(service, 2, TOO_WEAK_REWORDED)

    assert update["stage"] == "acceptance_author"
    assert not list((service / ".harness").glob("suite-review-points*"))


def test_a_finding_of_the_harness_left_open_twice_ends_the_review_too(service):
    """A mechanical finding the writers left as it was, after the QA lead has read the suite."""
    (service / "notes" / "acceptance" / "api.spec.js").write_text(NO_PRODUCT_CAN_PASS)
    first = _round(service, 1, result=measured(FAILED))
    assert first["stage"] == "acceptance_author"

    assert _locked(service, _round(service, 2, result=measured(FAILED)))


def test_a_test_no_product_can_pass_said_for_the_first_time_still_gets_its_one_repair(service):
    _round(service, 1, TOO_WEAK)

    update = _round(service, 2, TOO_WEAK, {"description": FAILS_A_RIGHT_ONE, "severity": "major"})

    assert update["stage"] == "acceptance_author"
    assert FAILS_A_RIGHT_ONE in update["acceptance_feedback"] and TOO_WEAK not in update["acceptance_feedback"]


def test_a_suite_the_qa_lead_never_read_is_not_locked_for_want_of_a_closed_point(service, monkeypatch):
    from app.tracing import APP_RUN_ID_KEY

    monkeypatch.setitem(the_review.CONFIG["configurable"], APP_RUN_ID_KEY, "one-run")
    monkeypatch.setattr("app.observability.transcript.read_live", lambda run_id, kinds: [])
    _round(service, 1, TOO_WEAK)

    assert _round(service, 2, TOO_WEAK)["stage"] == "acceptance_author"


def test_where_a_person_decides_about_open_findings_the_review_keeps_its_rounds(service, monkeypatch):
    monkeypatch.setenv("DELIVERY_MODE", "thorough")
    _round(service, 1, TOO_WEAK)

    assert _round(service, 2, TOO_WEAK)["stage"] == "acceptance_author"


def test_the_repair_of_a_locked_suite_keeps_its_rounds(service):
    _round(service, 1, TOO_WEAK)

    update = _round(service, 2, TOO_WEAK, state={"acceptance_return_to": "test"})

    assert update["stage"] == "acceptance_author"


# --- a test a finding calls wrong ---------------------------------------------------------------------------------------

def _contested(root, *names):
    return [name for name in names if locked_test_judged_first.contested_at_the_lock(root, name)]


def _locked_with(root, *findings):
    _round(root, 1, *findings)
    update = _round(root, 5, *findings, saved={
        "strengthened_once": True, suite_gate.REPAIRED_BEFORE_THE_LOCK: True,
        suite_gate.REPAIRED_AGAIN_BEFORE_THE_LOCK: True})
    assert _locked(root, update)
    return update


@pytest.mark.parametrize("finding", [
    TOO_STRICT,
    "acceptance/api.spec.js:4: the expected status is wrong; the brief gives 200",
    "AC-1: the status asserted here is stricter than the brief, which fixes only that the note is kept",
], ids=["named by its title", "named by a line of its file", "the one test of its criterion"])
def test_a_test_an_open_finding_calls_wrong_is_locked_contested(service, finding):
    _locked_with(service, finding)

    assert _contested(service, "[AC-1] creates")


@pytest.mark.parametrize("finding", [
    TOO_WEAK,
    "[AC-1] creates: this is not wrong, but it repeats what another test holds",
    "[AC-1] creates: no test here contradicts the brief; the body is never read back",
])
def test_a_finding_that_asks_for_more_of_a_test_contests_nothing(service, finding):
    _locked_with(service, finding)

    assert not _contested(service, "[AC-1] creates")


def test_a_finding_that_does_not_say_which_of_two_tests_is_wrong_contests_neither(service):
    (service / "notes" / "acceptance" / "api.spec.js").write_text(
        A_FAIR_TEST + A_FAIR_TEST.replace("[AC-1] creates", "[AC-1] lists").split("\n", 1)[1])
    _locked_with(service, "AC-1: the expected status is wrong; the brief gives 200")

    assert not _contested(service, "[AC-1] creates", "[AC-1] lists")


def test_with_the_switch_off_a_finding_contests_nothing(service, monkeypatch):
    monkeypatch.setenv(SWITCH, "off")
    _locked_with(service, TOO_STRICT)

    assert not _contested(service, "[AC-1] creates")


def test_a_test_so_contested_is_judged_at_its_first_failure_before_any_fixer(service, monkeypatch):
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner",
                        lambda root: lambda argv, category, project: {"returncode": 1, "stdout": ""})
    update = _locked_with(service, TOO_STRICT)
    (service / suite.RESULT_FILE).write_text(json.dumps({
        "ran": True, "passed": 0, "failed": 1,
        "criteria": {"AC-1": {"status": "failing", "text": "AC-1 holds",
                              "tests": [{"name": FAILED[0], "outcome": "failed", "message": FAILED[2]}]}}}))

    sent, seen = the_fix_stage.run(service, a_state(
        service, a_defect("[AC-1] creates fails: 200 is not 201", fix_attempts=0),
        document=SimpleNamespace(text="A note sent is kept."),
        acceptance_open_problems=update["acceptance_open_problems"]))

    assert sent.get("stage") == "acceptance_dispute" and "agent" not in seen.events
    assert TOO_STRICT in sent["dispute_reason"]
    assert not BANNED.search(sent["dispute_reason"])
