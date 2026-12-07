"""An agent is built on a chat model; a model with fallbacks hands over its primary.

Measured live: once a fallback model was configured, the default model became a `RunnableWithFallbacks`, the agent
library read it as a model name, and every new run failed at its first stage with `'CompatibleChatOpenAI' object has
no attribute 'count'`.
"""
from __future__ import annotations

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langgraph.checkpoint.memory import InMemorySaver

from app.agents.role_agent import a_chat_model, create_role_agent
from tests.a_role_agent import Answer, Scripted, Stopped


def test_a_model_with_fallbacks_hands_over_its_primary():
    primary = FakeListChatModel(responses=["a"])
    chain = primary.with_fallbacks([FakeListChatModel(responses=["b"])])

    assert not isinstance(chain, BaseChatModel)
    assert a_chat_model(chain) is primary


def test_a_role_agent_given_a_model_with_fallbacks_asks_its_primary(tmp_path, monkeypatch):
    monkeypatch.setattr("app.plugins.middleware.get_plugin_instructions", lambda keys, role: "")
    primary, fallback = Scripted(replies=[], requests=[], offered=[]), Scripted(replies=[], requests=[], offered=[])
    agent = create_role_agent(name="probe", stage="probe", system_prompt="You are the probe.\n", response_format=Answer,
                              model=primary.with_fallbacks([fallback]),
                              repo_root=str(tmp_path), checkpointer=InMemorySaver())

    with pytest.raises(Stopped):
        agent.invoke({"messages": [{"role": "user", "content": "go"}]}, {"configurable": {"thread_id": "t"}})

    assert primary.requests and not fallback.requests
