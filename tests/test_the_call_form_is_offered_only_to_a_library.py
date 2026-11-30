"""The library call form is offered to a library's architect only (OR.21).

Measured on a browser page run: the section's own description, which every product's architect reads, offered the
call form a library's contract lines take (LF.1750); the page's architect wrote its storage module's functions as call
lines (`AC-7 call storage.loadTasks(): Task[]`), the design review refused them each round as following none of the
forms, and the design escalated with 12 lines unchecked. Since the call form was added: the two library runs wrote
call lines, the two services none, the page 19.
"""
from __future__ import annotations

import re

from app.acceptance import contract_calls, interface_contract as ic
from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.stack_selector import StackSelectorOutput, TechnologyStack
from app.graph import workflow
from workflow_nodes import a_specification, an_architect, an_architect_state

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
#: The call form as the architect is shown it.
CALL_FORM = "call ledger.total([1, 2]) -> 3"

#: The page run's call lines, as its design review named them.
PAGE_RUN_LINES = [
    'AC-1 page / textbox "Title"',
    'AC-7 call storage.loadTasks(): Task[]',
    'AC-14 call storage.saveTasks(tasks): void',
    'AC-1 call storage.addTask("title", "desc") -> Task',
    'AC-6 call storage.addTask("", "desc") -> null',
    'AC-2 call storage.toggleTask(id) -> boolean',
]


def _stack(kind: str, language: str, framework: str, frontend: str = "") -> StackSelectorOutput:
    return StackSelectorOutput(technology_stack=TechnologyStack(
        language=language, framework=framework, frontend_framework=frontend, database="", testing_framework="pytest",
        product_kind=kind, additional_tools=[]), rationale="As the brief asks.")


def _asked(tmp_path, stack) -> str:
    state = an_architect_state(tmp_path, stack_selection=stack)
    from app.graph.specification_parts import PARTS

    # The core written, every other section left to the calls that write them from it.
    core = a_specification(**{name: [] for part in PARTS for name in part})
    _, agent, parts = an_architect(state, core, fast=True)
    assert parts, "the sections were not written in parts"
    return "\n".join([*agent, *parts])


def test_a_page_s_architect_is_never_shown_the_call_form(tmp_path):
    asked = _asked(tmp_path, _stack("browser_app", "TypeScript", "", "React"))

    assert CALL_FORM not in asked
    assert CALL_FORM not in (TechnicalSpecificationOutput.model_fields["interface_contract"].description or "")


def test_a_library_s_architect_and_its_contract_writer_are_shown_it(tmp_path):
    asked = _asked(tmp_path, _stack("library", "Python", ""))

    assert asked.count(contract_calls.LIBRARY_RULE.strip()) >= 2  # the architect's request and the section writer's
    assert CALL_FORM in contract_calls.LIBRARY_RULE
    assert not BANNED.search(contract_calls.LIBRARY_RULE)


def test_a_page_s_call_lines_are_named_as_calls_of_its_own_code():
    said = ic.unread_lines_finding(PAGE_RUN_LINES)

    assert "5 line(s) of the interface contract are calls of the product's own code" in said
    assert "`AC-7 call storage.loadTasks(): Task[]`" in said and "follow none of its forms" not in said
    assert ic.unread_lines_finding(PAGE_RUN_LINES, library=True).count("`AC-") == 2


def test_the_review_reads_the_kind_as_the_request_does(monkeypatch):
    monkeypatch.setenv("CONTRACT_UNREAD_LINES_AT_REVIEW", "on")
    state = {"technical_specification": a_specification(interface_contract=PAGE_RUN_LINES),
             "stack_selection": _stack("browser_app", "TypeScript", "", "React")}

    found = workflow._contract_lines_nothing_can_read(state)

    assert "own code" in found.description and "unit tests" in found.required_remediation
    assert not BANNED.search(found.required_remediation)
