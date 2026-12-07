"""A reply that spent its whole output budget reasoning gets one forced answer.

Measured on one run: 7 of 543 responses came back with `finish_reason: length`, no text and no tool call, each having
burned the full 30,000-token output budget on reasoning nobody ever saw. The run died when `test_round_2` ended that
way. Those replies had inputs of 34k-66k tokens while the run's largest input (77k) answered in 361 tokens, so it is
not an input problem: the next call gets the tools withheld and is asked for the answer.
"""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from app.agents.settled_answer import build_settled_answer_middleware

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


class _Ai:
    type = "ai"

    def __init__(self, *, finish: str = "stop", content: str = "", tool_calls: tuple[Any, ...] = (),
                 where: str = "response_metadata") -> None:
        setattr(self, where, {"finish_reason": finish})
        self.content = content
        self.tool_calls = list(tool_calls)


class _Tool:
    type = "tool"

    def __init__(self, call_id: str = "c0") -> None:
        self.content = "ok"
        self.tool_call_id = call_id


class _Answer(BaseModel):
    ok: bool = True


class _Request:
    def __init__(self, messages, tools):
        self.messages, self.tools, self.model, self.model_settings = messages, tools, None, {}

    def override(self, **changes):
        return _Request(changes.get("messages", self.messages), changes.get("tools", self.tools))


def _next_call_after(*history) -> Any:
    sent: list = []
    messages = [SimpleNamespace(type="human", content="Plan the milestone."), *history]
    middleware = build_settled_answer_middleware(_Answer, "technical_lead", step_limit=60)
    middleware.wrap_model_call(_Request(messages, [SimpleNamespace(name="ls"), SimpleNamespace(name="read_file")]),
                               sent.append)
    return sent[0]


def _told(request) -> str:
    return " ".join(str(m.get("content") if isinstance(m, dict) else getattr(m, "content", "")) for m in request.messages)


@pytest.mark.parametrize("reply", [
    _Ai(finish="length"),
    _Ai(finish="length", where="additional_kwargs"),
    _Ai(finish="length", content=" \n "),
], ids=["the measured reply", "the flag in additional_kwargs", "whitespace is not content"])
def test_the_call_after_a_reply_spent_on_reasoning_has_no_tools_and_is_asked_for_its_answer(monkeypatch, reply):
    monkeypatch.setenv("STABLE_TOOLS", "off")  # the bound tool list is what this reads

    request = _next_call_after(reply)

    told = _told(request)
    assert request.tools == []
    assert "per reply" in told and "structured response" in told and "blockers" in told
    assert "model-call budget" not in told, "the stage has calls left; telling it its budget is spent would be false"
    assert not BANNED.search(told)


@pytest.mark.parametrize("history", [
    (_Ai(finish="length"), SimpleNamespace(type="human", content="go on"),
     _Ai(finish="stop", tool_calls=({"name": "read_file", "id": "c0"},)), _Tool()),
    (_Ai(finish="length", tool_calls=({"name": "read_file", "id": "c0"},)), _Tool()),
    *(((_Ai(finish=finish, tool_calls=({"name": "read_file", "id": "c0"},)), _Tool()),)
      for finish in ("stop", "tool_calls", "", "content_filter")),
    (),
], ids=["only the most recent reply counts", "a cut reply that called a tool", "stop", "tool_calls", "no finish",
        "content_filter", "no reply yet"])
def test_a_reply_that_landed_is_not_taken_for_one_spent_on_reasoning(history):
    assert "per reply" not in _told(_next_call_after(*history))
