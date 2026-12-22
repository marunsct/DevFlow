"""On a self-hosted server with a large window, a stage's old messages are rewritten less often (the serving review
of 2026-12-21, item 5, behind `FEWER_REWRITES_ON_A_LARGE_WINDOW`).

Measured on one self-hosted server's request log: 476 follow-up calls (7%) rewrote six or more earlier messages and
computed 21,000 tokens each, while the server's decode speed did not depend on the context's length and each slot held
170,000 tokens against a configured window of 100,000. Hosted per-token APIs keep today's values.
"""
from __future__ import annotations

import json

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agents import observation_folding
from app.models import CompatibleChatOpenAI, server_profile

NAME = "FEWER_REWRITES_ON_A_LARGE_WINDOW"
SELF_HOSTED = "http://model-server:2001/v1"
HOSTED = "https://api.hosted-models.example/v1"
CONTENT = "line of the written file\n" * 400


@pytest.fixture(autouse=True)
def _the_deployment(monkeypatch, tmp_path):
    monkeypatch.setattr("app.server.runtime_settings.effective_environment", lambda *a, **k: {
        "LLM_PROVIDER": "local", "OPENAI_BASE_URL": SELF_HOSTED, "OPENAI_MODEL": "m", "OPENAI_API_KEY": "k"})
    monkeypatch.delenv("MODEL_CONTEXT_WINDOW", raising=False)
    monkeypatch.delenv("CTX_MAX_TOKENS", raising=False)
    monkeypatch.delenv("CTX_KEEP_MESSAGES", raising=False)
    monkeypatch.setenv("OBSERVATION_FOLDING", "on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RUN_TRANSCRIPT", "on")


def _server_reports(monkeypatch, address: str, slot: int) -> None:
    """The server's own /props, as this process read them."""
    monkeypatch.setattr(server_profile, "_RECORDED", server_profile.ServerProfile(slots=4, slot_context=slot))
    monkeypatch.setattr(server_profile, "_DESTINATION", (address, "m"))
    monkeypatch.setattr(server_profile, "_TRIED", True)


def _model(address: str = SELF_HOSTED) -> CompatibleChatOpenAI:
    return CompatibleChatOpenAI(model="m", base_url=address, api_key="k", max_retries=0)


def _compaction(model):
    from app.agents.role_agent import _compaction_middleware

    return _compaction_middleware("specialist_backend_1", model)[0]


def _conversation(turns: int) -> list:
    messages: list = [HumanMessage(content="Build the service.")]
    for n in range(turns):
        messages.append(AIMessage(content="", tool_calls=[
            {"id": f"w{n}", "name": "write_artifact", "args": {"relative_path": f"app/f{n}.py", "content": CONTENT}}]))
        messages.append(ToolMessage(content=f"wrote app/f{n}.py", tool_call_id=f"w{n}", name="write_artifact"))
    return messages


def _whole_from(sent: list) -> int:
    """The index of the first write call whose content is still whole."""
    return next(i for i, m in enumerate(sent) if isinstance(m, AIMessage) and m.tool_calls[0]["args"]["content"] == CONTENT)


def _shortened(model, tokens: int, turns: int = 30) -> tuple[list, bool]:
    return _compaction(model)._truncate_args(_conversation(turns), tokens)


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv(NAME, "on")


def test_on_a_large_window_old_writes_are_shortened_later(monkeypatch, on):
    """45,000 tokens is past the argument trigger of a 100,000-token window, not of a 170,000-token one."""
    _server_reports(monkeypatch, SELF_HOSTED, 170_000)

    _, modified = _shortened(_model(), 45_000)

    assert not modified


def test_on_a_large_window_the_shortened_part_grows_twenty_messages_at_a_time(monkeypatch, on):
    _server_reports(monkeypatch, SELF_HOSTED, 170_000)

    sent, modified = _shortened(_model(), 150_000, turns=25)

    # 51 messages, the kept tail from about the 36th: the boundary falls back to 20, where ten at a time gave 30.
    assert modified and _whole_from(sent) == 21


def test_with_the_switch_off_the_compaction_is_today_s(monkeypatch):
    _server_reports(monkeypatch, SELF_HOSTED, 170_000)
    monkeypatch.delenv(NAME, raising=False)
    today = [_shortened(_model(), tokens) for tokens in (45_000, 150_000)]
    monkeypatch.setenv(NAME, "off")

    off = [_shortened(_model(), tokens) for tokens in (45_000, 150_000)]

    assert off == today
    assert off[0][1] and _whole_from(_shortened(_model(), 150_000, turns=25)[0]) == 31


@pytest.mark.parametrize(("address", "slot"), [(HOSTED, 1_000_000), (SELF_HOSTED, 65_536)],
                         ids=["a hosted per-token API", "a self-hosted server with a small slot"])
def test_elsewhere_the_switch_changes_nothing(monkeypatch, address, slot):
    _server_reports(monkeypatch, address, slot)
    monkeypatch.setenv(NAME, "off")
    today = [_shortened(_model(address), tokens) for tokens in (45_000, 150_000)]
    monkeypatch.setenv(NAME, "on")

    assert [_shortened(_model(address), tokens) for tokens in (45_000, 150_000)] == today


def test_the_run_s_transcript_says_the_switch_acted(monkeypatch, on, tmp_path):
    from app.observability import switch_firing, transcript

    _server_reports(monkeypatch, SELF_HOSTED, 170_000)
    with transcript.asked_for("specialist_backend_1", "run-w"):
        _compaction(_model())

    records = [json.loads(line) for line in (tmp_path / "transcripts" / "run-w.jsonl").read_text().splitlines()]
    acted = [r for r in records if r["kind"] == "fewer_rewrites_on_a_large_window"]
    assert [(r["window"], r["fold_step"]) for r in acted] == [(170_000, 20)]
    assert NAME in switch_firing.fired(acted)


def test_the_fold_boundary_keeps_its_old_step_unless_given_one():
    assert observation_folding.boundary(37) == 30 and observation_folding.boundary(37, 20) == 20
