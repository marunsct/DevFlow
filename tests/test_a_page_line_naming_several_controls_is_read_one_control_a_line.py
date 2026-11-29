"""A page line naming several controls is read as one line a control, and a part no probe can find is refused (OR.6).

Measured on one browser run: four interface lines named two or three controls each (`AC-5 page / button "All" button
"Active" button "Completed"`), followed none of the contract's forms, and went unchecked at release; the design review
had asked for a rewrite and an escalation left it open. Each control is now the line it would have been written as
alone, and the design review is told of the parts written with a word no probe can find (`display "title"`).
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app.acceptance import interface_contract as ic
from app.graph import workflow

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
#: As the run wrote them.
LINES = [
    'AC-1 page / textbox "Title" textbox "Description" button "Add task"',
    'AC-3 page / button "Edit" textbox "Edit title" button "Save"',
    'AC-5 page / button "All" button "Active" button "Completed"',
    'AC-8 page / task-item display "title" display "description"',
]


def test_each_control_of_a_line_is_a_check_with_a_line_of_its_own():
    checks, unread = ic.parse(LINES)

    assert unread == []
    assert [(c.criterion, c.role, c.name) for c in checks[:3]] == [
        ("AC-1", "textbox", "Title"), ("AC-1", "textbox", "Description"), ("AC-1", "button", "Add task")]
    assert checks[0].line == 'AC-1 page / textbox "Title"' and checks[0].path == "/"
    assert [c.name for c in checks if c.criterion == "AC-5"] == ["All", "Active", "Completed"]
    assert {c.line for c in ic.checkable(checks)} >= {'AC-5 page / button "All"', 'AC-1 page / textbox "Description"'}


def test_a_line_naming_one_control_is_read_as_before():
    [check], unread = ic.parse(['AC-1 page /login textbox "Email"'])

    assert unread == [] and check.line == 'AC-1 page /login textbox "Email"' and check.role == "textbox"


def test_the_design_review_refuses_only_the_parts_no_probe_can_find():
    said = ic.unread_lines_finding(LINES)

    assert 'AC-8 page / display "title"' in said and 'AC-8 page / display "description"' in said
    assert "no ARIA role" in said
    assert "AC-5" not in said and "follow none of its forms" not in said
    assert ic.unread_lines_finding(LINES[:3]) == ""


def test_the_finding_asks_for_one_control_a_line_in_words_free_of_the_product_words(monkeypatch):
    monkeypatch.setenv("CONTRACT_UNREAD_LINES_AT_REVIEW", "on")
    stack = SimpleNamespace(language="JavaScript", framework="", frontend_framework="React", database="",
                            testing_framework="playwright", additional_tools=[], product_kind="browser_app")
    state = {"technical_specification": SimpleNamespace(interface_contract=LINES),
             "stack_selection": SimpleNamespace(technology_stack=stack), "architecture_revision_count": 0}

    found = workflow._contract_lines_nothing_can_read(state)

    assert found is not None and found.severity == "major"
    assert "one control a line" in found.required_remediation
    assert not BANNED.search(found.required_remediation + found.evidence)
