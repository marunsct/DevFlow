"""The lines chosen for a re-planning lead are chosen from what failed, and a request holding none says none (LF.1702).

Measured on one run: a Go service's re-planning lead opened on a request whose first 25,000 characters are the sprint
plan and the specification's contracts; its defects - unit tests that do not compile at `store_test.go:113` and
`note_test.go:440` - came after them. The one call that chooses the lines its memory holds is given the request's
first 6,000 characters, so it chose the product's code and the suite and none of the unit test files; the lead read
`note_test.go` 12 times. Its request then named no file as held and still said each was held whole and that reading
one again returns nothing new.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from app.agents import project_memory, ranges_chosen_first, review_files
from app.agents.technical_lead import build_milestone_planning_request

PROJECTS = Path(__file__).parent / "captured" / "projects"
PROJECT = "react-to-do-list-app"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FAILED_AT = "src/storage.test.ts:113:6: loadItems redeclared in this block"


class TheModel:
    """The model server: answers a range, and keeps what it was asked."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def invoke(self, messages, **kwargs):
        self.asked.append(messages[-1].content)
        return AIMessage(content=json.dumps({"ranges": [f"{PROJECT}/src/App.tsx: lines 1-20"]}))


@pytest.fixture
def root(monkeypatch, tmp_path):
    monkeypatch.setenv("RANGES_CHOSEN_BEFORE_A_READING_STAGE", "on")
    monkeypatch.setenv("MODEL_CONTEXT_WINDOW", "32000")
    ranges_chosen_first.forget()
    shutil.copytree(PROJECTS / PROJECT, tmp_path / PROJECT)
    (tmp_path / ".project-directory").write_text(PROJECT)
    yield tmp_path
    ranges_chosen_first.forget()


def _replan(root: Path) -> str:
    plan = "\n".join(f"{n}. The list keeps its items across a reload, sorted and filtered as the user left it."
                     for n in range(1, 120))
    attempt = {"number": 2, "reason": "exhausted remediation attempts", "defects": [
        {"status": "open", "owner": "ui_ux", "found_in_round": 3,
         "description": f"The unit tests fail. The runner's output ends: {FAILED_AT}"}]}
    return build_milestone_planning_request(plan, "Items kept", str(root), last_attempt=attempt)["messages"][0]["content"]


def test_the_lines_for_a_replan_are_chosen_knowing_what_failed(root):
    opening = _replan(root)
    assert opening.index(FAILED_AT) > ranges_chosen_first.MOST_ASK_CHARACTERS, "the record's shape: defects come late"
    model = TheModel()

    project_memory.render_for_a_stage(root, model, opening, "technical_lead")

    [asked] = model.asked
    assert FAILED_AT in asked


def test_what_the_choice_is_told_about_the_failure_uses_none_of_the_banned_words(root):
    model = TheModel()

    project_memory.render_for_a_stage(root, model, _replan(root), "technical_lead")

    [said] = [line for line in model.asked[0].splitlines() if line.startswith("What failed")]
    assert not BANNED.search(said)


def test_a_request_holding_no_file_whole_does_not_say_it_holds_them():
    request = "Plan the sprint.\n\n" + review_files.held_section(["api/server.go"], "technical_lead")

    text = review_files.with_the_held_line(request, [])

    assert "Held whole" not in text and "Reading one of them again" not in text
    assert "outlined in the project memory" in text, "the outline's sentence stays"
    assert text.startswith("Plan the sprint.")
