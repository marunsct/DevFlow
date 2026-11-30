"""Behind `REREAD_AFTER_A_SUMMARY` (LF.1862): lines a summary took out are read again, within the visit's bounds.

Measured over 54 runs (reading-limits review 2026-11-30): 17 of 29 refusals of "lines already read in this stage while
reading was withheld" refused text the request no longer held, 17 of 19 in the live medium run. One testing stage,
refused a 20-line config file three times after a summary, rewrote its own test file twice without reading it and
spent its 40 calls with no answer. The bounds (4 reads of one file, 16 in a visit) stay: they were built against a
builder that ran 134 reads in one stage.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import settled_answer, stage_memory
from app.agents.settled_answer import build_settled_answer_middleware

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FROM_DISK = "read from disk"
OFFERED = ("read_file", "grep", "ls", "write_artifact", "edit_artifact", "run_terminal_command")
CONFIG = "web/vite.config.ts"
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
def a_tester_with_thinking_off(monkeypatch, tmp_path):
    monkeypatch.setenv("STABLE_TOOLS", "on")
    monkeypatch.setenv("FIRST_REREAD_ANSWERED", "off")
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    monkeypatch.setenv("REREAD_AFTER_A_SUMMARY", "on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RUN_TRANSCRIPT", "on")
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "run-r")
    monkeypatch.setattr("app.observability.transcript._stage_from_config", lambda fallback: "specialist_testing_4")
    monkeypatch.setattr(settled_answer, "_thinking_stays_off_for_the_stage", lambda *a, **k: True)
    guard = build_settled_answer_middleware(Answer, "specialist_testing", 40)
    with stage_memory.remembering("a-tester-thread"):
        yield guard
    stage_memory.forget_everything()


def _read_after_a_summary(guard, path: str = CONFIG) -> ToolMessage:
    guard.wrap_model_call(_Request(messages=SUMMARISED, tools=[SimpleNamespace(name=n) for n in OFFERED], model=None,
                                   model_settings={}), lambda request: None)
    call = SimpleNamespace(tool_call={"name": "read_file", "id": "r1", "args": {"file_path": path}})
    return guard.wrap_tool_call(call, lambda request: ToolMessage(content=FROM_DISK, tool_call_id="r1"))


def test_a_read_a_summary_took_out_runs_again(a_tester_with_thinking_off):
    _read_after_a_summary(a_tester_with_thinking_off)

    assert _read_after_a_summary(a_tester_with_thinking_off).content == FROM_DISK


def test_the_fifth_read_of_one_file_is_refused_and_asks_for_the_answer_or_its_blockers(a_tester_with_thinking_off):
    answers = [_read_after_a_summary(a_tester_with_thinking_off) for _ in range(5)]

    assert [answer.content == FROM_DISK for answer in answers] == [True] * 4 + [False]
    assert CONFIG in answers[-1].content and "`blockers`" in answers[-1].content
    assert not BANNED.search(re.sub(r"'[^']*'", "", answers[-1].content))


def test_with_the_switch_off_the_second_read_is_refused(monkeypatch, a_tester_with_thinking_off):
    monkeypatch.setenv("REREAD_AFTER_A_SUMMARY", "off")
    _read_after_a_summary(a_tester_with_thinking_off)

    assert _read_after_a_summary(a_tester_with_thinking_off).content != FROM_DISK


def test_each_read_again_is_recorded_as_the_switch_acting(a_tester_with_thinking_off, tmp_path):
    from app.observability import switch_firing

    for _ in range(3):
        _read_after_a_summary(a_tester_with_thinking_off)

    records = [json.loads(line) for line in (tmp_path / "transcripts" / "run-r.jsonl").read_text().splitlines()]
    again = [r for r in records if r["kind"] == "reread_after_a_summary"]
    assert [(r["stage"], r["path"]) for r in again] == [("specialist_testing_4", CONFIG)] * 2
    assert "REREAD_AFTER_A_SUMMARY" in switch_firing.fired(records)
