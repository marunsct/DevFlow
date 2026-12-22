"""A call held by a budget that turns reasoning off keeps its conversation's effort name, where the server enforces
that budget (the serving review of 2026-12-21, item 6, behind `ONE_EFFORT_NAME_A_CONVERSATION`).

Measured on one self-hosted server: 62 switches from "high" to "low" inside one conversation recomputed 2.65M tokens
(a chat template that writes the effort into the prompt's opening), while the calls sent "low" already carried a
256-token reasoning budget that held them.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agents import thinking
from app.models import CompatibleChatOpenAI

NAME = "ONE_EFFORT_NAME_A_CONVERSATION"
SELF_HOSTED = "http://model-server:2001/v1"
MODEL = "a-reasoning-model.gguf"


@pytest.fixture(autouse=True)
def _a_fresh_process(monkeypatch, tmp_path):
    from app.models import named_answer, reasoning_budget

    monkeypatch.setattr(named_answer, "HONOURED", set())
    monkeypatch.setattr(reasoning_budget, "ENFORCED", set())
    monkeypatch.setattr(reasoning_budget, "OFF_BUDGETS", {})
    monkeypatch.setattr(thinking, "_least_effort", {})
    monkeypatch.setattr(thinking, "_effort_route", {})
    monkeypatch.setenv("REASONING_BUDGET", "on")
    monkeypatch.setenv("MODEL_SESSION_HEADER", "")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RUN_TRANSCRIPT", "on")


def _measured(*, budget: bool, route: str = thinking.FIELD_ROUTE) -> None:
    """What the model's diagnosis found: its least effort "low", sent by `route`; a budget enforced or not, and a
    chat-template thinking switch that does not work."""
    from app.models import reasoning_budget

    thinking.measured((SELF_HOSTED, MODEL), "low", route)
    reasoning_budget.learnt((SELF_HOSTED, MODEL), SimpleNamespace(
        reasoning_budget=budget, reasoning_budget_usable=budget, template_thinking_switch=False,
        zero_budget_answers=False))


def _client() -> CompatibleChatOpenAI:
    return CompatibleChatOpenAI(model=MODEL, base_url=SELF_HOSTED, api_key="k", max_retries=0, max_tokens=32_000,
                                reasoning_effort="high", extra_body={"chat_template_kwargs": {"enable_thinking": True}})


CONVERSATION = [SystemMessage(content="You review the service."), HumanMessage(content="Review it."),
                AIMessage(content="", tool_calls=[{"name": "ls", "args": {}, "id": "c1", "type": "tool_call"}]),
                ToolMessage(content="main.py", tool_call_id="c1")]


def _body(payload: dict) -> dict:
    """The JSON body the server reads: `extra_body` merged over the request's fields."""
    return {**{k: v for k, v in payload.items() if k != "extra_body"}, **(payload.get("extra_body") or {})}


def _effort(body: dict) -> str:
    return str((body.get("chat_template_kwargs") or {}).get("reasoning_effort") or body.get("reasoning_effort") or "")


def _calls(client) -> tuple[dict, dict]:
    """A step of the conversation, then a call of it that must answer without reasoning."""
    step = client._get_request_payload(CONVERSATION[:2])
    answer = client._get_request_payload(CONVERSATION, **thinking.answering_without_reasoning(client))
    return _body(step), _body(answer)


@pytest.mark.parametrize("route", [thinking.FIELD_ROUTE, thinking.TEMPLATE_ROUTE])
def test_where_a_budget_is_enforced_the_answer_call_keeps_the_effort_and_its_budget(monkeypatch, route):
    monkeypatch.setenv(NAME, "on")
    _measured(budget=True, route=route)

    step, answer = _calls(_client())

    assert _effort(step) == _effort(answer) == "high"
    assert answer["reasoning_budget_tokens"] == 256
    assert "reasoning_effort" not in (answer.get("chat_template_kwargs") or {})


def test_with_the_switch_off_the_calls_are_today_s(monkeypatch):
    _measured(budget=True)
    monkeypatch.delenv(NAME, raising=False)
    today = _calls(_client())
    monkeypatch.setenv(NAME, "off")

    off = _calls(_client())

    assert json.dumps(off, sort_keys=True, default=str) == json.dumps(today, sort_keys=True, default=str)
    assert _effort(off[1]) == "low" and off[1]["reasoning_budget_tokens"] == 256


def test_a_server_without_a_budget_is_sent_what_it_was(monkeypatch):
    _measured(budget=False)
    monkeypatch.setenv(NAME, "off")
    today = _calls(_client())
    monkeypatch.setenv(NAME, "on")

    on = _calls(_client())

    assert on == today and _effort(on[1]) == "low" and "reasoning_budget_tokens" not in on[1]


def test_the_run_s_transcript_says_the_effort_was_kept(monkeypatch, tmp_path):
    from app.observability import switch_firing, transcript

    monkeypatch.setenv(NAME, "on")
    _measured(budget=True)
    with transcript.asked_for("security_review", "run-e"):
        _calls(_client())

    records = [json.loads(line) for line in (tmp_path / "transcripts" / "run-e.jsonl").read_text().splitlines()]
    kept = [r for r in records if r["kind"] == "effort_name_kept"]
    assert [r["effort"] for r in kept] == ["high"] and NAME in switch_firing.fired(kept)


def test_the_admin_page_s_words_avoid_the_banned_words():
    from app.models.effort_kept import one_effort_switch

    words = set(re.findall(r"[\w-]+", one_effort_switch.explanation.lower()))
    assert not words & {"task", "tasks", "to-do", "todo", "button", "click", "checkbox"}
