"""Behind `THINKING_OFF_KEEPS_LOOKING_TOOLS` (LF.1863): with thinking off for the rest of a stage, it keeps the tools
that look, and a long deliberation over a read turns thinking off for one reply only.

Measured over 54 runs (reading-limits review 2026-11-30): stages with thinking kept off for the rest of them were
offered only the tools that change a file or run a command; they were 66 of 928 stages, had 7.0% of their calls
refused against 2.1% elsewhere, and took 168 whole-tool refusals, `ls`, `grep` and `read_command_output` among them.
53% of the withholding refusals came from those stages, most put there by two long deliberations over a read.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import deliberated_reads, settled_answer, stage_memory
from app.agents.settled_answer import build_settled_answer_middleware

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
OFFERED = ("read_file", "grep", "glob", "ls", "read_command_output", "search_the_web", "write_artifact",
           "edit_artifact", "run_terminal_command")
CONVERSATION = [
    HumanMessage(content="Make the failing check pass"),
    AIMessage(content="", tool_calls=[{"name": "run_terminal_command", "id": "c1", "args": {"command": ["npm", "test"]}}]),
    ToolMessage(content='{"returncode": 1, "stdout": "1 failed"}', tool_call_id="c1", name="run_terminal_command"),
]


class Answer(BaseModel):
    changed_files: list[str]


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


@pytest.fixture
def thinking_off_for_the_stage(monkeypatch, tmp_path):
    # STABLE_TOOLS off: this checks the bound tool list.
    monkeypatch.setenv("STABLE_TOOLS", "off")
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RUN_TRANSCRIPT", "on")
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "run-r")
    monkeypatch.setattr("app.observability.transcript._stage_from_config", lambda fallback: "specialist_testing_4")
    monkeypatch.setattr(settled_answer, "_thinking_stays_off_for_the_stage", lambda *a, **k: True)
    with stage_memory.remembering("a-tester-thread"):
        yield
    stage_memory.forget_everything()


def _sent() -> _Request:
    sent = []
    build_settled_answer_middleware(Answer, "specialist_testing", 40).wrap_model_call(
        _Request(messages=list(CONVERSATION), tools=[SimpleNamespace(name=n) for n in OFFERED], model=None,
                 model_settings={}), lambda request: sent.append(request))
    return sent[-1]


def _offered(request: _Request) -> list[str]:
    return sorted(tool.name for tool in request.tools)


def test_with_the_switch_on_the_stage_keeps_the_tools_that_look(monkeypatch, thinking_off_for_the_stage):
    monkeypatch.setenv("THINKING_OFF_KEEPS_LOOKING_TOOLS", "on")

    assert _offered(_sent()) == ["edit_artifact", "glob", "grep", "ls", "read_command_output", "read_file",
                                 "run_terminal_command", "write_artifact"]


def test_with_the_switch_off_only_the_tools_that_act_are_offered(monkeypatch, thinking_off_for_the_stage):
    monkeypatch.setenv("THINKING_OFF_KEEPS_LOOKING_TOOLS", "off")

    assert _offered(_sent()) == ["edit_artifact", "run_terminal_command", "write_artifact"]


def test_with_the_switch_on_the_stage_is_told_so_and_the_transcript_records_it_once(
        monkeypatch, thinking_off_for_the_stage, tmp_path):
    from app.observability import switch_firing

    monkeypatch.setenv("THINKING_OFF_KEEPS_LOOKING_TOOLS", "on")
    told = str(_sent().messages[-1]["content"])

    records = [json.loads(line) for line in (tmp_path / "transcripts" / "run-r.jsonl").read_text().splitlines()]
    assert "listings, searches" in told and not BANNED.search(told)
    assert [r["stage"] for r in records if r["kind"] == "thinking_off_keeps_looking_tools"] == ["specialist_testing_4"]
    assert "THINKING_OFF_KEEPS_LOOKING_TOOLS" in switch_firing.fired(records)


@pytest.mark.parametrize(("switch", "stays_off"), [("off", True), ("on", False)])
def test_two_long_deliberations_over_a_read_keep_thinking_off_only_with_the_switch_off(
        monkeypatch, tmp_path, switch, stays_off):
    from app.observability.transcript import record

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RUN_TRANSCRIPT", "on")
    monkeypatch.setenv("LONG_REASONING_BEFORE_A_READ", "on")
    monkeypatch.setenv("THINKING_OFF_KEEPS_LOOKING_TOOLS", switch)
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "run-r")
    for _ in range(2):
        record("run-r", "test_round_2", deliberated_reads.RECORD_KIND, message=deliberated_reads.SAID)

    assert deliberated_reads.stays_off_in("test_round_2") is stays_off
