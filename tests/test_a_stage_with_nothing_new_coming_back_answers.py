"""A stage whose last tool calls all gave it nothing new is left only the answer.

One run's architect on a local model began twenty replies with "I have
everything I need; I'll write the specification now" and each time called
`glob` or `ls` for a file it had already read, for 20 minutes. A 1-bit build
model sent one withheld query 23 more times; each call still ran.

STABLE_TOOLS is off where a test reads the bound tool list, which that fix keeps whole (it refuses a withheld call).
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents.settled_answer import (
    IDENTICAL_ANSWERS_BEFORE_WITHHOLDING_THE_TOOL as WITHHELD_AT,
    NOTHING_NEW_BEFORE_THE_ANSWER as NOTHING_NEW,
    WITHHELD_CALLS_BEFORE_THE_ANSWER as AGAIN,
    TOOLS_WITHHELD_NOTICE,
    build_settled_answer_middleware,
)


class Spec(BaseModel):
    product_scope: str


class _Request:
    def __init__(self, messages, tools=None):
        self.messages, self.tools, self.captured = messages, list(tools or ["glob", "ls", "read_file"]), {}

    def override(self, **changes):
        self.captured.update(changes)
        other = _Request(changes.get("messages", self.messages), changes.get("tools", self.tools))
        other.captured = self.captured
        return other


def _stage(results: list[str], tools: tuple[str, ...] = ("glob", "ls", "read_file")) -> list:
    messages: list = [HumanMessage(content="write the specification")]
    for index, result in enumerate(results):
        tool = tools[index % len(tools)]
        messages.append(AIMessage(content="I have everything I need; writing it now.", id=f"a{index}",
                                  tool_calls=[{"name": tool, "args": {"pattern": "docs/*"}, "id": f"c{index}"}]))
        messages.append(ToolMessage(content=result, tool_call_id=f"c{index}"))
    return messages


SAME = "[This `glob` returned exactly what it returned the 3 previous times you ran it in this stage.]"
NEW = "docs/technical_specification.md"
#: An unoffered tool's answer gives nothing new either.
INVALID = ["Error: edit_file is not a valid tool, try one of [glob, ls, read_file].",
           "Error: SearchReplace is not a valid tool, try one of [glob, ls, read_file]."]


def _captured(messages, tools=None):
    request = _Request(messages, tools)
    build_settled_answer_middleware(Spec, "principal_architect", 120).wrap_model_call(request, lambda r: r)
    return request.captured


@pytest.mark.parametrize("messages, tools", [
    pytest.param(_stage([NEW] + [SAME] * NOTHING_NEW), None, id="nothing new from the last calls"),
    pytest.param(_stage([NEW] + [INVALID[i % 2] for i in range(NOTHING_NEW)], tools=("edit_file", "SearchReplace")),
                 None, id="invalid tool errors repeated"),
])
def test_a_stage_getting_nothing_new_is_left_only_the_answer(monkeypatch, messages, tools):
    monkeypatch.setenv("STABLE_TOOLS", "off")
    captured = _captured(messages, tools)

    assert captured.get("tools") == []
    assert TOOLS_WITHHELD_NOTICE in str(captured["messages"][-1])


def test_a_withheld_tool_called_again_and_again_leaves_only_the_answer_naming_it(monkeypatch):
    monkeypatch.setenv("STABLE_TOOLS", "off")
    looking = [SimpleNamespace(name=name) for name in ("glob", "ls", "read_file", "changed_since_sprint")]
    captured = _captured(_stage([SAME] * (WITHHELD_AT + AGAIN), tools=("glob",)), looking)

    assert captured.get("tools") == []
    assert TOOLS_WITHHELD_NOTICE in str(captured["messages"][-1]) and "`glob`" in str(captured["messages"][-1])


@pytest.mark.parametrize("messages", [
    pytest.param(_stage([SAME] * (NOTHING_NEW - 1) + [NEW]), id="still learning"),
    pytest.param(_stage([SAME] * WITHHELD_AT, tools=("glob",)), id="one tool repeating is the repeat rung's"),
    pytest.param(_stage([SAME] * (WITHHELD_AT + 1), tools=("glob",)), id="one call of a withheld tool"),
])
def test_a_stage_not_yet_stalled_keeps_its_tools(messages):
    assert _captured(messages).get("tools") != []


def test_a_stage_that_also_writes_keeps_only_its_writers(monkeypatch):
    monkeypatch.setenv("STABLE_TOOLS", "off")
    tools = [SimpleNamespace(name=name) for name in ("glob", "read_file", "edit_artifact")]
    captured = _captured(_stage([SAME] * (WITHHELD_AT + AGAIN), tools=("glob",)), tools)

    assert [tool.name for tool in captured["tools"]] == ["edit_artifact"]


def test_a_stalled_stage_that_writes_keeps_its_writers_and_is_told_to_write(monkeypatch):
    """Fix stages stalled on reads the memory already held lost their writers too, and
    could only answer - each claimed changes it never made."""
    monkeypatch.setenv("STABLE_TOOLS", "off")
    # Stalled on listings, not on reads of files the memory holds: the memory is not named (LF.1861).
    from app.agents.settled_answer import _STALLED_WITH_WRITERS_NOT_HELD_NOTICE as NOTICE

    tools = [SimpleNamespace(name=n) for n in ("glob", "ls", "read_file", "edit_artifact", "write_artifact")]
    captured = _captured(_stage([NEW] + [SAME] * NOTHING_NEW), tools)

    assert sorted(t.name for t in captured["tools"]) == ["edit_artifact", "write_artifact"]
    assert NOTICE in str(captured["messages"][-1])
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", NOTICE, re.I)
