"""A red or amber brief is held to the brief: advice adding behaviour it does not name waits (LF.2113).

Measured on a medium run (red): the brief asked for no rate limit; the security adviser's limit was adopted into
sprint 1; the QA lead's finding that no test proved the 429 held the suite for a person, who answered "implement rate
limiting as requested in the brief" - the gate never said the brief had not asked for it. The locked limit and 72
tests signing in 78 times could not pass together.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from workflow_nodes import a_specification, an_architect, an_architect_state

from app.agents import held_to_the_brief
from app.agents.advice_review import adopted_to_build
from app.graph import escalation, suite_gate

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = ("# Team board\n## Features\n- Users can register, sign in and sign out\n- Users create, edit and delete "
         "records with a priority and a due date\n- All endpoints have proper error handling\n")
ADVICE = {"security_reliability": [
    "Rate limit sign-in to 20 attempts per 15 minutes per address, answering 429.",
    "Hash passwords with a slow hash.",
]}
DECISIONS = ["SR-1: adopted - security_and_privacy", "SR-2: adopted - security_and_privacy"]


def _the_specification_after_the_architect(tmp_path, verdict: str):
    state = an_architect_state(tmp_path, specialist_advice=ADVICE, fit={"verdict": verdict, "reasons": []},
                               document=SimpleNamespace(text=BRIEF))
    update, _, _ = an_architect(state, a_specification(specialist_advice_decisions=DECISIONS))
    return update["technical_specification"]


@pytest.mark.parametrize("verdict", ["red", "amber"])
def test_advice_naming_a_limit_the_brief_never_asks_for_is_not_built(tmp_path, verdict):
    specification = _the_specification_after_the_architect(tmp_path, verdict)

    owed = [line.split(":")[0] for line in adopted_to_build(ADVICE, specification)]

    assert owed == ["SR-2"]
    assert any(line.startswith("SR-1:") and "after the brief's criteria" in line and "rate limit" in line
               for line in specification.specialist_advice_decisions)


def test_a_brief_inside_the_envelope_keeps_the_advice_as_adopted(tmp_path):
    specification = _the_specification_after_the_architect(tmp_path, "green")

    assert [line.split(":")[0] for line in adopted_to_build(ADVICE, specification)] == ["SR-1", "SR-2"]


@pytest.mark.parametrize("brief", [
    BRIEF + "- Sign-in is rate limited\n",
    BRIEF + "- Limit sign-in attempts from one address\n",
    BRIEF + "- Throttle repeated sign-ins\n",
])
def test_a_brief_that_names_the_behaviour_keeps_it(brief):
    assert held_to_the_brief.unasked(ADVICE["security_reliability"][0], brief) == []


@pytest.mark.parametrize("item, behaviour", [
    ("Add a team_lead role who may reassign any record.", "user roles"),
    ("Soft delete records by setting deleted_at.", "soft delete"),
    ("Send an X-Record-Version header and refuse stale updates with 409.", "a version check on updates"),
])
def test_other_added_behaviour_is_named(item, behaviour):
    assert held_to_the_brief.unasked(item, BRIEF) == [behaviour]


def test_an_accessible_role_of_a_page_element_is_not_a_user_role():
    assert held_to_the_brief.unasked("Give the sign-in form the role form and a heading of level 1.", BRIEF) == []


def _a_suite_held_for_a_person(tmp_path: Path, finding: str, brief: str):
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "document": SimpleNamespace(text=brief),
        "escalation": {"kind": suite_gate.SUITE, "error": ""},
        suite_gate.KEY: {"round": 4, "findings": [{"number": 1, "source": suite_gate.QA_LEAD, "severity": "major",
                                                   "text": finding, "raised": 4, "status": "open"}]},
        "acceptance_round": 4,
        "decisions": [],
    }
    update = escalation.escalation(state, {"configurable": {"thread_id": "t"}}, None)
    return update, (tmp_path / "docs" / "reviews" / "escalation.md").read_text()


FINDING = ("AC-13: No test verifies rate limiting returns HTTP 429 with error_code 'RATE_LIMIT_EXCEEDED'. The sprint "
           "plan lists rate limiting (429) as part of AC-13's error handling.")


def test_the_gate_says_the_brief_does_not_ask_for_what_a_finding_wants_tested(tmp_path):
    update, page = _a_suite_held_for_a_person(tmp_path, FINDING, BRIEF)

    assert update["stage"] == "user_review_escalation"
    assert "Does the brief ask for it?" in page and "a rate limit: the brief does not name it" in page
    assert "the brief does not name it" in update["decisions"][-1]["rationale"]


def test_the_gate_quotes_the_brief_where_it_does_ask(tmp_path):
    _, page = _a_suite_held_for_a_person(tmp_path, FINDING, BRIEF + "- Sign-in is rate limited per address\n")

    assert 'a rate limit: the brief says "- Sign-in is rate limited per address"' in page


def test_a_finding_naming_no_added_behaviour_adds_nothing_to_the_gate(tmp_path):
    _, page = _a_suite_held_for_a_person(tmp_path, "AC-2: no test edits a record's due date.", BRIEF)

    assert "Does the brief ask for it?" not in page


def test_what_the_gate_and_the_decisions_say_holds_no_product_words():
    said = held_to_the_brief.what_the_brief_says([FINDING, "Add a team_lead role."], BRIEF)

    assert said and not BANNED.search(" ".join(said) + held_to_the_brief.AFTER_THE_BRIEF)
    assert not BANNED.search(" ".join(escalation.the_brief_on({"document": SimpleNamespace(text=BRIEF)}, [FINDING])))
