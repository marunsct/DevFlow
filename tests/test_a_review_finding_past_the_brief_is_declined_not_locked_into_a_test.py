"""A review finding asking for behaviour the brief never names is declined on a brief past the envelope (LF.2131).

Measured on a medium run (red): the brief asked for no rate limit; the QA lead's finding that no test proved a 429 held
the suite for a person, the answer locked a test of it, and the suite could not be green as a whole. Advice adding such
behaviour was already declined (LF.2113); now, past the measured envelope (a red or amber kept fit):

- a QA lead's finding, or an architecture reviewer's, that asks for a behaviour of `ADDED_BEHAVIOURS` the brief does
  not name is recorded by the harness as "declined - the brief does not name it" and sent to nobody;
- such a behaviour written into the specification's own prose goes to the architect as a finding to remove.

A green brief, and a finding that only mentions the behaviour, are as before.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from workflow_nodes import a_specification, an_architecture_review

from app.agents import held_to_the_brief
from app.agents.architecture_reviewer import ArchitectureReviewFinding, ArchitectureReviewOutput
from tests.the_acceptance_review import A_FAIR_TEST, PASSED, a_service_suite, measured, qa_lead, reviewed

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = ("# Team board\n## Features\n- Users can register, sign in and sign out\n- Users create, edit and delete "
         "records with a priority and a due date\n- All endpoints have proper error handling\n")
#: The measured gate finding, in its own words.
FINDING = ("AC-13: No test verifies rate limiting returns HTTP 429 with error_code 'RATE_LIMIT_EXCEEDED'. The sprint "
           "plan lists rate limiting (429) as part of AC-13's error handling.")
RED = {"fit": {"verdict": "red", "reasons": []}}
GREEN = {"fit": {"verdict": "green", "reasons": []}}


def _the_suite_reviewed(tmp_path, finding: str, fit: dict):
    a_service_suite(tmp_path, A_FAIR_TEST)
    return reviewed(tmp_path, measured(PASSED), rounds=1, brief=BRIEF, state=fit,
                    review=qa_lead(False, finding))[0]


@pytest.mark.parametrize("verdict", ["red", "amber"])
def test_a_qa_lead_s_finding_asking_for_a_limit_the_brief_never_names_is_declined(tmp_path, verdict):
    update = _the_suite_reviewed(tmp_path, FINDING, {"fit": {"verdict": verdict, "reasons": []}})

    assert update["stage"] != "acceptance_author"
    declined = [d for d in update["decisions"] if d["decision"] == held_to_the_brief.DECLINED]
    assert len(declined) == 1 and "a rate limit" in declined[0]["question"]
    assert declined[0]["decided_by"] == "auto"
    assert not BANNED.search(declined[0]["question"] + declined[0]["rationale"])


def test_on_a_green_brief_the_finding_goes_back_to_the_writers_as_before(tmp_path):
    update = _the_suite_reviewed(tmp_path, FINDING, GREEN)

    assert update["stage"] == "acceptance_author" and FINDING in update["acceptance_feedback"]


def test_a_finding_that_only_mentions_the_limit_is_kept(tmp_path):
    spend_less = ("AC-2: its eight tests each sign in again and are answered 429 once the sign-in limit is spent; "
                  "sign in once in the shared setup.")

    update = _the_suite_reviewed(tmp_path, spend_less, RED)

    assert update["stage"] == "acceptance_author" and spend_less in update["acceptance_feedback"]


def test_a_finding_whose_behaviour_the_brief_names_is_kept(tmp_path):
    a_service_suite(tmp_path, A_FAIR_TEST)

    update, _ = reviewed(tmp_path, measured(PASSED), rounds=1, brief=BRIEF + "- Sign-in is rate limited\n", state=RED,
                         review=qa_lead(False, FINDING))

    assert update["stage"] == "acceptance_author"


def _the_design_reviewed(tmp_path, review, *, fit=RED, specification=None):
    return an_architecture_review(tmp_path, review, state={
        **fit, "document": SimpleNamespace(text=BRIEF),
        **({"technical_specification": specification} if specification is not None else {})})[0]


def test_an_architecture_reviewer_s_finding_asking_for_a_limit_is_a_declined_note(tmp_path):
    review = ArchitectureReviewOutput(status="changes_required", findings=[ArchitectureReviewFinding(
        severity="major", description="The sign-in route has no rate limiting.", evidence="security_and_privacy",
        required_remediation="Add a rate limit of 5 attempts per minute answering 429.")])

    update = _the_design_reviewed(tmp_path, review)

    assert update["stage"] != "principal_architect"
    assert update["architecture_review"].findings[0].severity == "minor"
    assert any(d["decision"] == held_to_the_brief.DECLINED for d in update["decisions"])


THE_PROSE_S_LIMIT = "Sign-in is rate limited to 20 attempts per 15 minutes per address, answering 429."


def test_a_limit_in_the_specification_s_prose_goes_to_the_architect_to_remove(tmp_path):
    specification = a_specification(security_and_privacy=["Passwords are hashed.", THE_PROSE_S_LIMIT])

    update = _the_design_reviewed(tmp_path, ArchitectureReviewOutput(status="approved", findings=[]),
                                  specification=specification)

    assert update["stage"] == "principal_architect"
    finding = update["architecture_review"].findings[-1]
    assert finding.severity == "major" and "a rate limit" in finding.description and THE_PROSE_S_LIMIT in finding.description
    assert "Take a rate limit out" in finding.required_remediation
    assert not BANNED.search(finding.description + finding.required_remediation)


@pytest.mark.parametrize("fit, prose", [
    pytest.param(GREEN, THE_PROSE_S_LIMIT, id="a green brief"),
    pytest.param(RED, "No rate limiting is applied in this release.", id="a sentence keeping it out"),
])
def test_what_is_not_added_behaviour_on_a_held_brief_raises_nothing(tmp_path, fit, prose):
    specification = a_specification(security_and_privacy=[prose])

    update = _the_design_reviewed(tmp_path, ArchitectureReviewOutput(status="approved", findings=[]),
                                  fit=fit, specification=specification)

    assert update["stage"] != "principal_architect"


def test_a_limit_only_in_the_advice_decisions_is_left_to_the_advice_s_own_hold():
    specification = a_specification(specialist_advice_decisions=[f"SR-1: declined - {THE_PROSE_S_LIMIT}"])

    assert held_to_the_brief.in_the_specification_s_prose(specification, BRIEF) == []
