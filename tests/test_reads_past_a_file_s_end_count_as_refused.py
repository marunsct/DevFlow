"""A read whose window starts past its file's end counts toward the read rung, as a refused read does.

Measured on one run: one reply paged a 58-line specification to line 20,000; the windows past its end brought nothing
back and none of them counted, so no rung acted on them.
"""
from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents.settled_answer import build_settled_answer_middleware


class Verdict(BaseModel):
    status: str
    reason: str


class _Tool:
    def __init__(self, name):
        self.name = name


class _Request:
    def __init__(self, messages, tools):
        self.messages = messages
        self.tools = tools
        self.captured: dict = {}

    def override(self, **changes):
        self.captured.update(changes)
        other = _Request(changes.get("messages", self.messages), changes.get("tools", self.tools))
        other.captured = self.captured
        return other


def _past_the_end(times):
    messages = [HumanMessage(content="review it")]
    for i in range(times):
        offset = 100 * (i + 1)
        messages.append(AIMessage(content="", id=f"a{i}", tool_calls=[
            {"name": "read_file", "id": f"c{i}", "args": {"file_path": "/docs/spec.md", "offset": offset}}]))
        messages.append(ToolMessage(content=f"Error: Line offset {offset} exceeds file length (58 lines)",
                                    tool_call_id=f"c{i}", name="read_file", status="error"))
    messages.append(AIMessage(content="reading on", id="last"))
    return messages


def _decided(messages):
    request = _Request(messages, [_Tool("read_file"), _Tool("grep"), _Tool("write_artifact")])
    build_settled_answer_middleware(Verdict, "architecture_review", 40).wrap_model_call(request, lambda r: r)
    return str((request.captured.get("messages") or [""])[-1])


def test_three_reads_past_a_file_s_end_turn_the_read_rung(monkeypatch):
    monkeypatch.setenv("STABLE_TOOLS", "off")
    from app.agents import stage_memory

    stage_memory.forget_everything()

    said = _decided(_past_the_end(3))

    assert "file by file" in said


def test_one_read_past_the_end_leaves_reading_alone(monkeypatch):
    monkeypatch.setenv("STABLE_TOOLS", "off")
    from app.agents import stage_memory

    stage_memory.forget_everything()

    assert "file by file" not in _decided(_past_the_end(1))
