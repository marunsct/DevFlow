"""The harness's own finding that contract lines follow none of its forms is not put to the contradiction rulings (LF.2030).

Measured on one run: the escalation's one rulings call was given three open findings - the harness's "7 line(s) of the
interface contract follow none of its forms" first, two contradictions after it. The model spent all five of its
rulings on the form finding, one per contract line, each setting an acceptance criterion against the interface's
description; all five were rejected, and neither contradiction was ruled on. A finding about the form of lines is no
contradiction between two statements, and the call can do nothing with it.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.acceptance import interface_contract
from app.graph import escalation

SAYS_EMPTY = "GET /health answers 200 with an empty body"
SAYS_JSON = "GET /health answers 200 with a JSON object naming the status"
CONTRADICTION = "[blocking] The health criterion and the API contract are mutually exclusive"
UNREAD_LINE = "AC-2 command monitor status --verbose shows the full status"


class Specification(BaseModel):
    acceptance_criteria: list[str] = [SAYS_EMPTY]
    api_and_event_contracts: list[str] = [f"{SAYS_JSON}, as the monitoring expects"]
    interface_contract: list[str] = [UNREAD_LINE]


class Model:
    def __init__(self, reply: str):
        self.reply, self.asked = reply, []

    def invoke(self, messages, **kwargs):
        self.asked.append(messages[-1].content)
        return SimpleNamespace(content=self.reply)


def _the_form_finding() -> str:
    return "[major] " + interface_contract.unread_lines_finding([UNREAD_LINE])


def _ruling(finding: int) -> str:
    return json.dumps({"rulings": [{"finding": finding, "first_statement": SAYS_EMPTY, "second_statement": SAYS_JSON,
                                    "stands": "second", "why": "The brief asks for a status."}]})


def _decide(tmp_path, model):
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "document": SimpleNamespace(text="The health route says the service's status."),
        "technical_specification": Specification(),
        "escalation": {"kind": "design", "findings": [_the_form_finding(), CONTRADICTION], "error": "Still asks."},
    }
    return escalation.escalation(state, {}, SimpleNamespace(judgement_model=model))


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("SETTLE_SPEC_CONTRADICTIONS", "on")
    monkeypatch.delenv("SHARED_FACTS", raising=False)
    monkeypatch.delenv("PREMIUM_PROJECT_INTELLIGENCE", raising=False)


def test_the_rulings_call_is_not_given_the_form_finding(tmp_path, on):
    model = Model(_ruling(2))

    _decide(tmp_path, model)

    assert len(model.asked) == 1
    assert "follow none of its forms" not in model.asked[0]
    assert f"2. {CONTRADICTION}" in model.asked[0]


def test_the_contradiction_after_it_keeps_its_number_and_is_settled(tmp_path, on):
    update = _decide(tmp_path, Model(_ruling(2)))

    known = update["known_issues"]
    assert any(line.startswith("Design review finding settled by DR-") and CONTRADICTION in line for line in known)
    assert any(line.startswith("Design review left open") and "follow none of its forms" in line for line in known)


def test_with_only_the_form_finding_open_no_call_is_made(tmp_path, on):
    model = Model(_ruling(1))
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "document": SimpleNamespace(text="The health route says the service's status."),
        "technical_specification": Specification(),
        "escalation": {"kind": "design", "findings": [_the_form_finding()], "error": "Still asks."},
    }

    escalation.escalation(state, {}, SimpleNamespace(judgement_model=model))

    assert model.asked == []


def test_a_ruling_said_to_settle_the_form_finding_is_not_kept(tmp_path, on):
    update = _decide(tmp_path, Model(_ruling(1)))

    assert not any("contradicts itself" in d["question"] for d in update["decisions"])
    assert not any(line.startswith("Design review finding settled by DR-") for line in update["known_issues"])
