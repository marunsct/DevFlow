"""A stage that only reads, with thinking off for the rest of it, is refused a read of what its conversation holds
(LF.1762, behind `READS_PER_FILE_IN_READ_ONLY_STAGES`).

Measured over 32 stored runs: the planning lead's replies made without reasoning re-read a file already read in the
visit in 59% of their reads, against 15% for its replies that reasoned; one lead made 50 calls in 22 minutes reading
the same five files up to eight times each. A writing stage at that point has its reads decided file by file (LF.1527);
a stage that only reads - the lead, the scrum master, a reviewer - kept every tool and nothing was decided.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import read_only_stages_read_per_file, settled_answer, stage_memory
from app.agents.settled_answer import build_settled_answer_middleware

FROM_DISK = "read from disk"
OFFERED = ("ls", "read_file", "glob", "grep")


class Plan(BaseModel):
    milestone_scope: list[str]


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


def _a_lead_with_thinking_off(monkeypatch, switch: str):
    monkeypatch.setenv("READS_PER_FILE_IN_READ_ONLY_STAGES", switch)
    monkeypatch.setenv("STABLE_TOOLS", "on")
    monkeypatch.setenv("FIRST_REREAD_ANSWERED", "off")
    monkeypatch.setattr(settled_answer, "_thinking_stays_off_for_the_stage", lambda *a, **k: True)
    guard = build_settled_answer_middleware(Plan, "technical_lead", 40)
    conversation = [
        HumanMessage(content="Plan the sprint"),
        AIMessage(content="", tool_calls=[{"name": "read_file", "id": "a1", "args": {"file_path": "src/store.cs"}}]),
        ToolMessage(content="     1\tclass Store {}\n     2\t\n", tool_call_id="a1", name="read_file"),
    ]
    sent = []
    guard.wrap_model_call(_Request(messages=conversation, tools=[SimpleNamespace(name=n) for n in OFFERED],
                                   model=None, model_settings={}), lambda request: sent.append(request))
    return guard, sent


def _read(guard, path: str) -> str:
    call = SimpleNamespace(tool_call={"name": "read_file", "id": "r1", "args": {"file_path": path}})
    return str(guard.wrap_tool_call(call, lambda request: ToolMessage(content=FROM_DISK, tool_call_id="r1")).content)


@pytest.fixture
def remembered():
    with stage_memory.remembering("a-lead-thread"):
        yield
    stage_memory.forget_everything()


def test_a_read_of_lines_the_lead_holds_is_refused_and_a_new_file_is_read(monkeypatch, remembered):
    guard, sent = _a_lead_with_thinking_off(monkeypatch, "on")

    assert (_read(guard, "src/store.cs") != FROM_DISK, _read(guard, "src/routes.cs")) == (True, FROM_DISK)


def test_the_lead_keeps_its_read_tools_and_is_told_why(monkeypatch, remembered):
    guard, sent = _a_lead_with_thinking_off(monkeypatch, "on")

    told = str(sent[-1].messages[-1]["content"])
    assert "decided file by file" in told and [t.name for t in sent[-1].tools] == list(OFFERED)


def test_off_the_lead_reads_as_before(monkeypatch, remembered):
    guard, sent = _a_lead_with_thinking_off(monkeypatch, "off")

    assert _read(guard, "src/store.cs") == FROM_DISK


def test_the_notice_names_no_product_word():
    banned = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

    assert not banned.search(read_only_stages_read_per_file.NOTICE)
