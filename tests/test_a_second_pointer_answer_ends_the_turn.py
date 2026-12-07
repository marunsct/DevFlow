"""A second read the project memory answers ends the stage's reading (Initiative BC).

A read of a file the memory holds is answered with a pointer to it, and the stall
rule waited for five results with nothing new before acting: three more full
prefills and replies per stall, 774 pointer answers on one run. The files are in
the conversation already, so the second pointer is the stall.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import project_memory
from app.agents.settled_answer import (
    TOOLS_WITHHELD_NOTICE,
    _STALLED_WITH_WRITERS_NOTICE,
    build_settled_answer_middleware,
)

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
POINTER = f"`docs/a.md` {project_memory.HELD_POINTER}, whole and as it is now. {project_memory.POINTER_ENDS_READING}"


class Answer(BaseModel):
    summary: str


class _Request:
    def __init__(self, messages, tools):
        self.messages, self.tools, self.captured = messages, tools, {}

    def override(self, **changes):
        self.captured.update(changes)
        other = _Request(changes.get("messages", self.messages), changes.get("tools", self.tools))
        other.captured = self.captured
        return other


def _stage(results: list[str]) -> list:
    messages: list = [HumanMessage(content="make the change")]
    for index, result in enumerate(results):
        messages.append(AIMessage(content="", id=f"a{index}", tool_calls=[
            {"name": "read_file", "args": {"file_path": f"docs/{index}.md"}, "id": f"c{index}"}]))
        messages.append(ToolMessage(content=result, tool_call_id=f"c{index}"))
    return messages


def _captured(messages, names):
    request = _Request(messages, [SimpleNamespace(name=n) for n in names])
    build_settled_answer_middleware(Answer, "specialist_backend_0", 120).wrap_model_call(request, lambda r: r)
    return request.captured


@pytest.mark.parametrize("tools, kept, notice", [
    (("read_file", "glob", "edit_artifact"), ["edit_artifact"], _STALLED_WITH_WRITERS_NOTICE),
    (("read_file", "glob"), [], TOOLS_WITHHELD_NOTICE),
], ids=["a writer keeps only its writers", "a reviewer keeps only its answer"])
def test_a_second_pointer_in_a_row_ends_the_reading(monkeypatch, tools, kept, notice):
    # STABLE_TOOLS off: this checks the bound tool list, which that fix keeps whole (it refuses a withheld call).
    monkeypatch.setenv("STABLE_TOOLS", "off")
    captured = _captured(_stage(["new bytes", POINTER, POINTER]), tools)

    assert [t.name for t in captured["tools"]] == kept
    assert notice in str(captured["messages"][-1])


def test_one_pointer_is_not_yet_a_stall():
    captured = _captured(_stage(["new bytes", POINTER]), ("read_file", "glob", "edit_artifact"))

    assert "tools" not in captured or [t.name for t in captured["tools"]] != ["edit_artifact"]


def test_the_pointer_uses_none_of_the_banned_words():
    assert not BANNED.search(project_memory.POINTER_ENDS_READING)
