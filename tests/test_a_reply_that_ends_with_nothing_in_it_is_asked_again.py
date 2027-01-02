"""A reply that ended by itself with no text and no tool call is asked again, its tools kept (LF.2480).

Measured over 66 hours: 31 such replies of the stage that writes the acceptance suite, in 23 runs. The harness took each
as the end of the stage and asked for the closing report, so a whole round passed with no test written.
"""
from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from pydantic import BaseModel

from app.agents import ended_while_thinking, settled_answer, thinking


class _Report(BaseModel):
    changed_files: list[str]


@pytest.fixture(autouse=True)
def _a_server_that_can_switch_thinking_off(monkeypatch):
    monkeypatch.setattr(thinking, "least_reasoning_effort", lambda model: "none")


def _nothing(reason: str = "stop") -> AIMessage:
    return AIMessage(content="", response_metadata={"finish_reason": reason})


def _called(name: str, **args: Any) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"c-{name}"}],
                     response_metadata={"finish_reason": "tool_calls"})


def _answer() -> AIMessage:
    return AIMessage(content='{"changed_files": ["a.spec.js"]}', response_metadata={"finish_reason": "stop"})


class _Model(GenericFakeChatModel):
    """Gives its replies in turn, and keeps what it was asked."""

    asked: list = []

    def bind_tools(self, tools: Any, **_: Any) -> Any:
        return self

    def _generate(self, messages: Any, *args: Any, **kwargs: Any) -> Any:
        self.asked.append(list(messages))
        return super()._generate(messages, *args, **kwargs)


def _stage(*replies: AIMessage):
    """A writing stage run to its end: the files it wrote, and what the model was asked at each call."""
    from langchain.agents import create_agent

    wrote: list[str] = []

    @tool
    def write_artifact(relative_path: str) -> str:
        """Write a file."""
        wrote.append(relative_path)
        return "written"

    model = _Model(messages=iter(replies), asked=[])
    agent = create_agent(model, [write_artifact], middleware=[
        settled_answer.build_settled_answer_middleware(_Report, "testing", step_limit=40)])
    agent.invoke({"messages": [HumanMessage(content="Write the tests.")]})
    return wrote, model.asked


def test_the_file_the_stage_owes_is_written_after_a_reply_with_nothing_in_it():
    wrote, asked = _stage(_nothing(), _called("write_artifact", relative_path="a.spec.js"), _answer())

    assert wrote == ["a.spec.js"]
    assert ended_while_thinking.NOTICE in str(asked[1][-1].content)


def test_replies_with_nothing_in_them_do_not_go_on_for_ever():
    _, asked = _stage(*(_nothing() for _ in range(9)))

    assert len(asked) == 3


def test_a_stage_that_has_answered_ends_on_such_a_reply():
    _, asked = _stage(_called("write_artifact", relative_path="a.spec.js"),
                      AIMessage(content='{"changed_files": ["a.spec.js"]}',
                                tool_calls=[{"name": "write_artifact", "args": {"relative_path": "b"}, "id": "c2"}]),
                      _nothing(), _answer())

    assert len(asked) == 3


class _Request:
    def __init__(self, messages: list, model: Any, settings: dict | None = None):
        self.messages, self.model, self.model_settings = messages, model, settings or {}
        self.tools = [SimpleNamespace(name="write_artifact"), SimpleNamespace(name="read_file")]

    def override(self, **changes: Any) -> "_Request":
        copy = _Request(changes.get("messages", self.messages), self.model,
                        changes.get("model_settings", self.model_settings))
        copy.tools = changes.get("tools", self.tools)
        return copy


def _asked_after(messages: list) -> _Request:
    from app.models import CompatibleChatOpenAI

    model = CompatibleChatOpenAI(base_url="http://model-server:1234/v1", api_key="k", model="m", max_tokens=10)
    seen: dict = {}
    settled_answer.build_settled_answer_middleware(_Report, "testing", step_limit=40).wrap_model_call(
        _Request(messages, model), lambda request: seen.setdefault("request", request))
    return seen["request"]


def _thinks(request: _Request) -> bool:
    extra = request.model_settings.get("extra_body") or {}
    return (extra.get("chat_template_kwargs") or {}).get("enable_thinking") is not False


def test_the_next_reply_goes_without_thinking_and_keeps_every_tool():
    request = _asked_after([HumanMessage(content="Write the tests."), _nothing()])

    assert not _thinks(request)
    assert [tool.name for tool in request.tools] == ["write_artifact", "read_file"]


def test_thinking_is_back_on_the_reply_after():
    """Two such replies in a stage do not take thinking away for the rest of it: what it writes needs it."""
    worked = [_called("write_artifact", relative_path="a"), ToolMessage(content="written", tool_call_id="c-write_artifact")]

    assert _thinks(_asked_after([HumanMessage(content="Write."), _nothing(), *worked, _nothing(), *worked]))


def test_the_words_it_is_asked_with_name_no_product_and_no_control():
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", ended_while_thinking.NOTICE, re.I)
