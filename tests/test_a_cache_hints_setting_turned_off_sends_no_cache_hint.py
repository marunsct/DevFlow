"""`MODEL_CACHE_HINTS=off` sends no cache mark and no cache key; a comma list sends only the parts it names."""
from __future__ import annotations

import json

import httpx
import pytest
from langchain_core.messages import HumanMessage, SystemMessage

from app import models
from app.config import load_settings
from app.observability.transcript import asked_for


def _openai_compatible_body(address: str) -> tuple[dict, httpx.Request]:
    seen: list[httpx.Request] = []

    def server(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
        })

    model = models.CompatibleChatOpenAI(
        model="m", base_url=address, api_key="k", max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(server)),
    )
    with asked_for("architect", "run-one"):
        model.invoke([HumanMessage(content="go on")])
    return json.loads(seen[-1].content), seen[-1]


def _anthropic_payload() -> dict:
    model = models.build_default_chat_model(load_settings({
        "LLM_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k", "OPENAI_MODEL": "claude-haiku-5-5",
    }))
    return model._get_request_payload([SystemMessage(content="You review."), HumanMessage(content="Review it.")])


@pytest.fixture(autouse=True)
def _defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_CALL_GATE_DIR", str(tmp_path))
    for name in ("MODEL_SESSION_HEADER", "MODEL_SESSION_SCOPE", "OPENAI_ENDPOINT_KIND"):
        monkeypatch.delenv(name, raising=False)


def test_off_sends_no_hint_anywhere(monkeypatch):
    monkeypatch.setenv("MODEL_CACHE_HINTS", "off")

    hosted, _ = _openai_compatible_body("https://api.example-host.com/v1")
    local, request = _openai_compatible_body("http://gpu:9090/v1")
    anthropic = _anthropic_payload()

    assert "prompt_cache_key" not in hosted and "prompt_cache_key" not in local
    assert request.headers.get("X-Olla-Session-ID") == "run-one:architect"  # the balancer's header is its own setting
    assert "cache_control" not in json.dumps(anthropic)


def test_a_list_sends_only_the_parts_it_names(monkeypatch):
    monkeypatch.setenv("MODEL_CACHE_HINTS", "anthropic,local")

    hosted, _ = _openai_compatible_body("https://api.example-host.com/v1")
    local, _ = _openai_compatible_body("http://gpu:9090/v1")

    assert "prompt_cache_key" not in hosted and local["prompt_cache_key"] == "run-one:architect"
    assert "cache_control" in json.dumps(_anthropic_payload())


def test_unset_is_every_part():
    from app.models.cache_hints import cache_hint_parts

    assert cache_hint_parts({}) == {"anthropic", "hosted", "local"}
    assert cache_hint_parts({"MODEL_CACHE_HINTS": "off"}) == set()
