"""An OpenAI-compatible request carries its conversation as `prompt_cache_key`, hosted or self-hosted.

A hosted host keeps the requests of one key where their cached opening is; until now only a self-hosted balancer was
told the conversation (in a header), and a hosted API nothing.
"""
from __future__ import annotations

import json

import httpx
import pytest
from langchain_core.messages import HumanMessage

from app import models
from app.observability.transcript import asked_for


def _a_model_server(address: str, seen: list[httpx.Request], refuse_the_key: bool = False):
    def server(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if refuse_the_key and "prompt_cache_key" in json.loads(request.content):
            return httpx.Response(400, json={"error": {"message": "Unrecognized request argument: prompt_cache_key"}})
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
        })

    return models.CompatibleChatOpenAI(
        model="m", base_url=address, api_key="k", max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(server)),
    )


def _sent(address: str, stage: str | None = "defect_fix_2_3", run: str = "run-one", refuse_the_key: bool = False):
    seen: list[httpx.Request] = []
    model = _a_model_server(address, seen, refuse_the_key)
    with asked_for(stage or "", run):
        model.invoke([HumanMessage(content="go on")])
    return seen


@pytest.fixture(autouse=True)
def _the_default_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_CALL_GATE_DIR", str(tmp_path))
    for name in ("MODEL_SESSION_HEADER", "MODEL_SESSION_SCOPE", "OPENAI_ENDPOINT_KIND", "MODEL_CACHE_HINTS"):
        monkeypatch.delenv(name, raising=False)


def test_a_hosted_request_carries_its_conversation_as_the_key():
    request = _sent("https://api.example-host.com/v1")[-1]

    assert json.loads(request.content)["prompt_cache_key"] == "run-one:defect_fix_2_3"
    assert "x-olla-session-id" not in request.headers


def test_a_self_hosted_request_carries_the_key_beside_the_header():
    request = _sent("http://gpu:9090/v1")[-1]

    assert request.headers.get("X-Olla-Session-ID") == "run-one:defect_fix_2_3"
    assert json.loads(request.content)["prompt_cache_key"] == "run-one:defect_fix_2_3"


def test_by_request_the_self_hosted_key_stays_the_conversation_while_the_header_is_fresh(monkeypatch):
    monkeypatch.setenv("MODEL_SESSION_SCOPE", "request")

    first = _sent("http://gpu:9090/v1")[-1]
    second = _sent("http://gpu:9090/v1")[-1]

    assert first.headers.get("X-Olla-Session-ID") != second.headers.get("X-Olla-Session-ID")
    assert json.loads(first.content)["prompt_cache_key"] == json.loads(second.content)["prompt_cache_key"] == "run-one:defect_fix_2_3"


def test_a_self_hosted_call_with_no_conversation_sends_no_key():
    request = _sent("http://gpu:9090/v1", stage=None)[-1]

    assert "prompt_cache_key" not in json.loads(request.content)


def test_a_hosted_call_with_no_conversation_keys_on_its_run_not_a_fresh_value():
    first = _sent("https://api.example-host.com/v1", stage=None)[-1]
    second = _sent("https://api.example-host.com/v1", stage=None)[-1]

    assert json.loads(first.content)["prompt_cache_key"] == json.loads(second.content)["prompt_cache_key"] == "run-one"


def test_a_server_that_refuses_the_key_is_asked_again_without_it_and_never_sent_it_again():
    address = "https://refuses.example-host.com/v1"
    seen = _sent(address, refuse_the_key=True)

    assert len(seen) == 2 and "prompt_cache_key" not in json.loads(seen[-1].content)
    assert "prompt_cache_key" not in json.loads(_sent(address, refuse_the_key=True)[-1].content)
