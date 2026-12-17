"""An Anthropic request marks its system prompt, its tools and the end of its conversation for the prompt cache.

Measured on a hosted run: 8-9% of 29M input tokens were read from the cache; the large prompts of the agents' loops
were paid for in full on every turn. Anthropic caches only up to a marked block, and takes at most four marks.
"""
from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.config import load_settings
from app.models import build_default_chat_model

A_TOOL = {
    "name": "read_file", "description": "Read a file of the workspace.",
    "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
}
ANOTHER_TOOL = {**A_TOOL, "name": "list_files", "description": "List the workspace's files."}

A_TURN = [
    SystemMessage(content="You are the reviewer of this workspace."),
    HumanMessage(content="Review the change."),
    AIMessage(content="", tool_calls=[{"name": "read_file", "args": {"path": "a.txt"}, "id": "t1"}]),
    ToolMessage(content="the file's text", tool_call_id="t1"),
]


@pytest.fixture(autouse=True)
def _the_default_setting(monkeypatch):
    monkeypatch.delenv("MODEL_CACHE_HINTS", raising=False)


def _payload(messages=A_TURN, **kwargs) -> dict:
    model = build_default_chat_model(load_settings({
        "LLM_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k", "OPENAI_MODEL": "claude-haiku-5-5",
    }))
    return model._get_request_payload(messages, tools=[A_TOOL, ANOTHER_TOOL], **kwargs)


def _marks(payload: dict) -> int:
    """Anthropic's count: every marked block or tool definition, and the automatic mark when asked for."""
    def counted(value) -> int:
        if isinstance(value, list):
            return sum(counted(item) for item in value)
        if isinstance(value, dict):
            return ("cache_control" in value) + counted(value.get("content"))
        return 0

    return counted(payload.get("system")) + counted(payload.get("tools")) + counted(payload.get("messages")) + (
        "cache_control" in payload
    )


def test_the_system_prompt_the_tools_and_the_last_turn_are_marked():
    payload = _payload()

    assert payload["system"][-1]["cache_control"] == {"type": "ephemeral"}
    assert payload["tools"][-1]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in payload["tools"][0]
    assert payload["messages"][-1]["content"][-1]["cache_control"] == {"type": "ephemeral"}
    assert _marks(payload) == 3


def test_the_bound_tool_definitions_are_not_changed_for_later_calls():
    _payload()

    assert "cache_control" not in A_TOOL and "cache_control" not in ANOTHER_TOOL


def test_marks_the_agent_library_already_made_are_kept_and_never_past_four():
    """The agent library's caching middleware marks the system prompt and the last tool and asks for automatic caching
    of the tail; nothing is doubled."""
    marked_system = SystemMessage(content=[{
        "type": "text", "text": "You are the reviewer.", "cache_control": {"type": "ephemeral", "ttl": "5m"},
    }])
    payload = _payload([marked_system, *A_TURN[1:]], cache_control={"type": "ephemeral", "ttl": "5m"})

    assert _marks(payload) <= 4
    assert "cache_control" not in payload["messages"][-1]["content"][-1]
    assert sum("cache_control" in block for block in payload["system"]) == 1


def test_a_request_already_at_four_marks_gets_no_more():
    many = [
        SystemMessage(content="You are the reviewer."),
        *[HumanMessage(content=[{"type": "text", "text": f"part {n}", "cache_control": {"type": "ephemeral"}}])
          for n in range(4)],
        HumanMessage(content="And now?"),
    ]
    payload = _payload(many)

    assert _marks(payload) == 4


def test_a_short_prompt_is_still_sent_with_its_marks():
    payload = _payload([HumanMessage(content="hi")])

    assert payload["messages"][-1]["content"] == [{"type": "text", "text": "hi", "cache_control": {"type": "ephemeral"}}]
