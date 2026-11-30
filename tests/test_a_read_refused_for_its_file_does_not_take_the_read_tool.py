"""A read refused for its own file does not count toward taking the read tool away whole (LF.1860).

Measured on a medium run's testing stage with thinking off for the rest of it: after a summary, three reads of a
20-line config file it needed for a failing check were refused one by one as "already read in this stage while reading
was withheld". Those three refusals carried the marker the whole-tool rung counts, so the next call withheld the read
tool for the rest of the stage: the stage rewrote its own test file twice without reading it, spent its 40 calls with
no answer and began again. Over 54 runs, 54 of 102 thinking-off whole-tool read refusals came after three or more
per-file refusals.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import settled_answer, stage_memory
from app.agents.settled_answer import build_settled_answer_middleware
from app.agents.workspace_backend import READ_REFUSED_MARKER

FROM_DISK = "read from disk"
OFFERED = ("read_file", "grep", "ls", "write_artifact", "edit_artifact", "run_terminal_command")
CONFIG = "web/vite.config.ts"
#: What the summarised conversation still holds: the request and a search, no read.
SUMMARISED = [
    HumanMessage(content="Write the unit tests"),
    AIMessage(content="", tool_calls=[{"name": "grep", "id": "g1", "args": {"pattern": "environment"}}]),
    ToolMessage(content="web/vite.config.ts:9: environment: 'node'", tool_call_id="g1", name="grep"),
]


class Answer(BaseModel):
    changed_files: list[str]


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


@pytest.fixture
def a_tester_with_thinking_off(monkeypatch):
    monkeypatch.setenv("STABLE_TOOLS", "on")
    monkeypatch.setenv("FIRST_REREAD_ANSWERED", "off")
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    monkeypatch.setenv("REREAD_AFTER_A_SUMMARY", "off")
    monkeypatch.setattr(settled_answer, "_thinking_stays_off_for_the_stage", lambda *a, **k: True)
    guard = build_settled_answer_middleware(Answer, "specialist_testing", 40)
    with stage_memory.remembering("a-tester-thread"):
        yield guard
    stage_memory.forget_everything()


def _a_call(guard, messages) -> None:
    guard.wrap_model_call(_Request(messages=messages, tools=[SimpleNamespace(name=n) for n in OFFERED], model=None,
                                   model_settings={}), lambda request: None)


def _read(guard, path: str, call_id: str = "r1") -> ToolMessage:
    call = SimpleNamespace(tool_call={"name": "read_file", "id": call_id, "args": {"file_path": path}})
    return guard.wrap_tool_call(call, lambda request: ToolMessage(content=FROM_DISK, tool_call_id=call_id))


def _with_results(results: list[str]) -> list:
    """The summarised conversation and then each result as one read's answer."""
    messages = list(SUMMARISED)
    for number, content in enumerate(results):
        messages.append(AIMessage(content="", tool_calls=[{"name": "read_file", "id": f"x{number}",
                                                           "args": {"file_path": CONFIG}}]))
        messages.append(ToolMessage(content=content, tool_call_id=f"x{number}", name="read_file", status="error"))
    return messages


def test_three_reads_refused_after_a_summary_leave_a_new_file_readable(a_tester_with_thinking_off):
    """The captured sequence: one read after a summary, then three of the same lines refused after later summaries."""
    _a_call(a_tester_with_thinking_off, SUMMARISED)
    assert _read(a_tester_with_thinking_off, CONFIG).content == FROM_DISK
    refusals = []
    for _ in range(3):
        _a_call(a_tester_with_thinking_off, SUMMARISED)
        refusals.append(str(_read(a_tester_with_thinking_off, CONFIG).content))
    assert all(text != FROM_DISK for text in refusals)

    _a_call(a_tester_with_thinking_off, _with_results(refusals))

    assert _read(a_tester_with_thinking_off, "web/src/App.test.ts").content == FROM_DISK


def test_with_thinking_off_repeats_the_backend_refused_leave_reads_decided_per_file(a_tester_with_thinking_off):
    repeats = [f"{READ_REFUSED_MARKER} '{CONFIG}' again: this returns nothing you have not already been given."] * 3

    _a_call(a_tester_with_thinking_off, _with_results(repeats))

    assert _read(a_tester_with_thinking_off, "web/src/App.test.ts").content == FROM_DISK
