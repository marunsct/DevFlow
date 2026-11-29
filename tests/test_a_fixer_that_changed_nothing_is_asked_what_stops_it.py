"""A fix stage that spends its calls, changes no file and writes no answer is asked once, without tools, what stops the
change (LF.1745).

Measured on a page product: two fixers of one criterion wrote out in their reasoning why its locked test could not
pass ("the filter matches BOTH list items ... But I can't change the test!"), spent every call reshaping a page that
was right and answered nothing; the stage ended at its budget with no blocker for the harness to read, and the dispute
over the test was held only when the attempt's rounds were spent.
"""
from __future__ import annotations

import re

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import settled_answer
from app.agents.compaction import FILES_WRITTEN
from app.agents.settled_answer import build_settled_answer_middleware

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LIMIT = 16


class Fixed(BaseModel):
    changed_files: list[str]
    blockers: list[str] = []


class _Tool:
    def __init__(self, name):
        self.name = name


TOOLS = [_Tool(n) for n in ("read_file", "grep", "edit_artifact", "write_artifact", "run_terminal_command")]


class _Request:
    def __init__(self, messages):
        self.messages = messages
        self.tools = list(TOOLS)
        self.captured: dict = {}

    def override(self, **changes):
        self.captured.update(changes)
        other = _Request(changes.get("messages", self.messages))
        other.captured = self.captured
        return other


def _reads(count: int, *, wrote: bool = False, last_says: str = "") -> list:
    """A fix stage of `count` model calls, each a read of a new file - the first an edit when `wrote` - with no
    answer, its last reply's call not run yet; `last_says`, when given, is its last reply, prose and no call."""
    messages: list = [HumanMessage(content="fix the defect")]
    for n in range(count):
        if n == count - 1 and last_says:
            messages.append(AIMessage(content=last_says, id=f"a{n}"))
            return messages
        call = ({"name": "edit_artifact", "args": {"relative_path": "app/page.js"}, "id": f"c{n}"} if wrote and n == 0
                else {"name": "read_file", "args": {"file_path": f"app/f{n}.js"}, "id": f"c{n}"})
        messages.append(AIMessage(content="", id=f"a{n}", tool_calls=[call]))
        if n < count - 1:
            messages.append(ToolMessage(content=f"   1  contents {n}", tool_call_id=f"c{n}"))
    return messages


@pytest.fixture
def a_fixer(monkeypatch):
    monkeypatch.setenv("STABLE_TOOLS", "off")
    monkeypatch.setattr(settled_answer, "_the_graph_stage", lambda role="": "defect_fix_2_4")


def _decided(messages):
    return build_settled_answer_middleware(Fixed, "specialist_ui_ux", LIMIT).after_model({"messages": messages}, None)


def _the_next_call(messages):
    request = _Request(messages)
    build_settled_answer_middleware(Fixed, "specialist_ui_ux", LIMIT).wrap_model_call(request, lambda r: r)
    offered = request.captured.get("tools")
    return ({t.name for t in request.tools} if offered is None else {t.name for t in offered},
            str(request.captured.get("messages", [""])[-1]))


@pytest.mark.parametrize("last_says", ["", "I need to look at the list markup again."])
def test_a_fixer_that_spent_its_calls_and_changed_nothing_is_not_ended_yet(a_fixer, last_says):
    update = _decided(_reads(LIMIT, last_says=last_says))

    assert (update or {}).get("jump_to") != "end"


def test_its_one_call_past_the_budget_has_no_tools_and_asks_what_stops_the_change(a_fixer):
    offered, said = _the_next_call(_reads(LIMIT + 1)[:-1])

    assert offered == set()
    assert "`blockers`" in said and "changed no file" in said


def test_the_call_after_it_ends_the_stage(a_fixer):
    update = _decided(_reads(LIMIT + 1)[:-1] + [AIMessage(content="still thinking", id="late")])

    assert (update or {}).get("jump_to") == "end"


def test_a_fixer_that_changed_a_file_ends_at_its_budget_as_before(a_fixer):
    assert (_decided(_reads(LIMIT, wrote=True)) or {}).get("jump_to") == "end"


def test_a_change_made_before_a_summary_counts_as_a_change(a_fixer):
    messages = _reads(LIMIT)
    messages[0] = HumanMessage(content="summary", additional_kwargs={FILES_WRITTEN: ["app/page.js"]})

    assert (_decided(messages) or {}).get("jump_to") == "end"


def test_a_stage_that_is_not_a_fixer_ends_at_its_budget_as_before(monkeypatch):
    monkeypatch.setattr(settled_answer, "_the_graph_stage", lambda role="": "specialist_backend_1")

    assert (_decided(_reads(LIMIT)) or {}).get("jump_to") == "end"


def test_what_the_fixer_is_asked_names_no_product_word():
    assert not BANNED.search(settled_answer.NOTHING_CHANGED_SAY_WHAT_STOPS_IT)
