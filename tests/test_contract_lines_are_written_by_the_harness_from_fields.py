"""The interface contract's lines are written by the harness from fields the architect gives, and a line no reader can
check is asked for again, then moved out of the contract, while the specification can still change.

Measured over fifteen runs (Fable deep review 2026-12-10, B8): every run shipped "N line(s) of the interface contract
were not checked at release"; the design review raised lines that followed none of the forms as a major finding in
three runs, and the runs went on with them unchanged.
"""
from __future__ import annotations

import json
import re

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.acceptance import contract_lines
from app.acceptance.interface_contract import parse
from app.agents.principal_architect import TechnicalSpecificationOutput

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


class _Model:
    """A chat model at the edge: answers each call with the next reply and keeps what it was asked."""

    def __init__(self, *replies: str) -> None:
        self.replies, self.asked = list(replies), []

    def invoke(self, messages, **_kw):
        self.asked.append(messages)
        return AIMessage(content=self.replies.pop(0))


def test_entries_given_as_fields_become_lines_every_reader_can_check():
    specification = TechnicalSpecificationOutput.model_validate({"interface_contract": [
        {"criterion": "AC-2", "method": "get", "path": "/notes/{id}", "condition": "for an id no note has",
         "statuses": [404]},
        {"criterion": "AC-4", "page": "/", "role": "textbox", "name": "Title"},
        {"criterion": "AC-5", "command": "`ledger add 12.50`", "exit": 0, "stdout": "total: 12.50"},
    ]})

    lines = specification.interface_contract

    assert lines == ["AC-2 GET /notes/{id} for an id no note has -> 404", 'AC-4 page / textbox "Title"',
                     "AC-5 command ledger add 12.50 -> stdout 'total: 12.50' exit 0"]
    checks, unread = parse(lines)
    assert unread == []
    assert [(c.kind, c.method or c.role or c.command, c.status or c.exit_code) for c in checks] == [
        ("http", "GET", 404), ("page", "textbox", 0), ("command", "ledger add 12.50", 0)]


def test_a_line_written_as_text_is_kept_as_written_and_a_stored_specification_still_loads():
    lines = ["AC-1 POST /notes -> 201", "AC-9 call textkit.slugify('A b') -> 'a-b'"]

    specification = TechnicalSpecificationOutput.model_validate({"interface_contract": lines})

    assert specification.interface_contract == lines
    assert TechnicalSpecificationOutput.model_validate(specification.model_dump()).interface_contract == lines


def test_fields_that_give_no_line_are_kept_as_text_a_reader_names_unreadable():
    specification = TechnicalSpecificationOutput.model_validate({"interface_contract": [
        {"criterion": "AC-3", "method": "GET", "path": "/notes"}]})

    assert parse(specification.interface_contract)[1] == ["criterion: AC-3; method: GET; path: /notes"]


def test_a_line_no_reader_can_check_is_asked_again_as_fields_and_one_still_unreadable_is_moved_out():
    specification = TechnicalSpecificationOutput(
        interface_contract=["AC-1 POST /notes -> 201", "AC-2 the list shows newest first",
                            "AC-3 notes are kept across restarts"],
        api_and_event_contracts=["POST /notes creates a note"])
    model = _Model(json.dumps({"1": {"criterion": "AC-2", "method": "GET", "path": "/notes", "statuses": [200]},
                               "2": None}))

    held = contract_lines.with_the_contract_readable(specification, model, library=False)

    assert held.interface_contract == ["AC-1 POST /notes -> 201", "AC-2 GET /notes -> 200"]
    assert held.api_and_event_contracts[0] == "POST /notes creates a note"
    assert "AC-3 notes are kept across restarts" in held.api_and_event_contracts[1]
    assert len(model.asked) == 1
    asked = model.asked[0][-1].content
    assert "1. AC-2 the list shows newest first" in asked and "2. AC-3 notes are kept across restarts" in asked
    assert "AC-1 POST /notes" not in asked


def test_a_contract_every_reader_can_check_costs_no_call():
    built: list[int] = []
    specification = TechnicalSpecificationOutput(interface_contract=["AC-1 POST /notes -> 201"])

    held = contract_lines.with_the_contract_readable(specification, lambda: built.append(1), library=False)

    assert held.interface_contract == ["AC-1 POST /notes -> 201"] and built == []


def test_a_call_line_is_asked_again_only_where_the_product_is_no_library():
    call = "AC-9 call textkit.slugify('A b') -> 'a-b'"
    specification = TechnicalSpecificationOutput(interface_contract=[call])

    as_a_library = contract_lines.with_the_contract_readable(specification, _Model(), library=True)
    as_a_service = contract_lines.with_the_contract_readable(specification, _Model("{}"), library=False)

    assert as_a_library.interface_contract == [call]
    assert as_a_service.interface_contract == [] and call in as_a_service.api_and_event_contracts[-1]


def test_what_the_model_is_told_avoids_the_banned_words():
    lines = ["AC-2 the list shows newest first"]
    told = [contract_lines.request(lines, [0], library=False), contract_lines.request(lines, [0], library=True),
            TechnicalSpecificationOutput.model_fields["interface_contract"].description]

    assert all("criterion" in text for text in told)
    assert [BANNED.findall(text) for text in told] == [[], [], []]


class _Endpoint(BaseChatModel):
    """The model endpoint for a whole architect stage: the contract's lines asked again are answered as fields; every
    other call (the settling reads) answers nothing to change."""

    asked: list = []

    @property
    def _llm_type(self) -> str:
        return "stand-in"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        self.asked.append(text)
        reply = ({"1": {"criterion": "AC-2", "method": "DELETE", "path": "/notes/{id}", "statuses": [204, 404]}}
                 if "follow none of the forms" in text else {})
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=json.dumps(reply)))])


def test_the_architect_s_specification_leaves_its_stage_with_every_contract_line_checkable(tmp_path):
    from workflow_nodes import a_specification, an_architect, an_architect_state

    endpoint = _Endpoint()
    endpoint.asked = []
    draft = a_specification(interface_contract=["AC-1 GET /notes -> 200", "AC-2 deleting a note removes it"])

    update, _, _ = an_architect(an_architect_state(tmp_path), draft, patches={
        "app.models.build_default_chat_model": lambda *args, **kwargs: endpoint})

    assert update["technical_specification"].interface_contract == [
        "AC-1 GET /notes -> 200", "AC-2 DELETE /notes/{id} -> 204 or 404"]
