"""A model server that says how many tokens one request may hold, in its model list or its self-description, is read.

The harness read a server's per-request window only from a `/props` body and from one desktop server's own model lists.
Every other OpenAI-compatible server - most of those an owner might serve a model with - answered every capacity
question with "unknown", so the window stayed the configured one however much smaller the server's was, and nothing
sized from the window (the request fit, the larger window, the server health page) saw the server at all. Many of them
publish the window where any client can read it: in the standard model list (`GET <base>/models`), or in a documented
self-description. The bodies below are the documented ones, cut to the fields that matter:

- `max_model_len` in a model-list entry: https://github.com/vllm-project/vllm (`ModelCard`, entrypoints serve/engine
  protocol) and https://github.com/sgl-project/sglang (`ModelCard`, srt/entrypoints/openai/protocol.py);
- `context_length`: https://openrouter.ai/docs/api/api-reference/models/get-models ("Maximum context length in tokens");
- `context_window`: https://console.groq.com/docs/api-reference (list models example);
- `max_context_length`: https://docs.mistral.ai/api/endpoint/models (model card);
- `context_length` of a running model at `GET /api/ps`: https://docs.ollama.com/api/ps ("Context length for the running
  model"; the server reports the per-request `num_ctx` and starts its engine with that times its parallel requests);
- `max_total_tokens` at `GET /info`: https://github.com/huggingface/text-generation-inference docs/openapi.json (`Info`).
"""
from __future__ import annotations

import io
import json
import urllib.error
import uuid

import pytest

from app.agents import context_budget, large_window
from app.models import CompatibleChatOpenAI, server_profile

#: The real reader: the suite's conftest replaces `read` for every test so none reads a developer's own server.
REAL_READ = server_profile.read

MODEL = "served-model"


class _ModelServer:
    """A hand-written spy at the HTTP edge: an OpenAI-compatible server publishing `bodies` by path suffix and answering
    404 to everything else."""

    def __init__(self) -> None:
        self.bodies: dict[str, object] = {}
        self.asked: list[str] = []

    def urlopen(self, request, timeout=None):
        url = request.full_url
        self.asked.append(url)
        for suffix, body in self.bodies.items():
            if url.endswith(suffix):
                return io.BytesIO(json.dumps(body).encode())
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)


@pytest.fixture
def server(monkeypatch, tmp_path):
    """The default endpoint at an address no other test uses, a local provider, nothing declared or set by hand."""
    address = f"http://model-{uuid.uuid4().hex[:10]}:8000/v1"
    monkeypatch.setenv("OPENAI_BASE_URL", address)
    monkeypatch.setenv("OPENAI_MODEL", MODEL)
    monkeypatch.setenv("LLM_PROVIDER", "local")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    for name in ("MODEL_SERVER_SLOTS", "MODEL_SERVER_SLOT_CONTEXT", "MODEL_CONTEXT_WINDOW", "OPENAI_ENDPOINT_KIND",
                 "SWITCH_OVERRIDES_FROM_SETTINGS", "FEWER_REWRITES_ON_A_LARGE_WINDOW"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(server_profile, "read", REAL_READ)
    spy = _ModelServer()
    spy.address = address
    monkeypatch.setattr(server_profile.urllib.request, "urlopen", spy.urlopen)
    server_profile.forget()
    server_profile._WITHOUT_PROPS.clear()
    yield spy
    server_profile.forget()
    server_profile._WITHOUT_PROPS.clear()


def _list(*entries: dict) -> dict:
    return {"object": "list", "data": list(entries)}


DOCUMENTED = {
    "a model list's max_model_len": ("/v1/models", _list(
        {"id": MODEL, "object": "model", "created": 1734000000, "owned_by": "server", "root": MODEL, "parent": None,
         "max_model_len": 32768, "permission": []}), 32768),
    "a model list's context_length": ("/v1/models", _list(
        {"id": "another/model", "name": "Another", "context_length": 200000},
        {"id": MODEL, "name": "Served", "context_length": 8192, "top_provider": {"context_length": 8192}}), 8192),
    "a model list's context_window": ("/v1/models", _list(
        {"id": MODEL, "object": "model", "created": 1693721698, "owned_by": "Meta", "active": True,
         "context_window": 131072, "max_completion_tokens": 32768}), 131072),
    "a model list's max_context_length": ("/v1/models", _list(
        {"id": MODEL, "object": "model", "owned_by": "owner", "capabilities": {"completion_chat": True},
         "max_context_length": 32768, "type": "base"}), 32768),
    "a running model's context_length": ("/api/ps", {"models": [
        {"name": f"{MODEL}:latest", "model": f"{MODEL}:latest", "size": 5137025024, "digest": "2ae6f6dd7a3d",
         "expires_at": "2024-06-04T14:38:31.83753-07:00", "size_vram": 5137025024, "context_length": 16384}]}, 16384),
    "a server's info max_total_tokens": ("/info", {
        "model_id": MODEL, "max_concurrent_requests": 128, "max_best_of": 2, "max_stop_sequences": 4,
        "max_input_tokens": 1024, "max_total_tokens": 2048, "validation_workers": 2, "max_client_batch_size": 32,
        "router": "text-generation-router", "version": "0.5.0"}, 2048),
}


@pytest.mark.parametrize("path, body, window", DOCUMENTED.values(), ids=DOCUMENTED.keys())
def test_the_window_a_server_publishes_is_the_tokens_a_request_gets(server, path, body, window):
    server.bodies = {path: body}

    profile = server_profile.read(server.address, model=MODEL)

    assert profile is not None
    assert (profile.slot_context, profile.slots) == (window, None)


def test_the_window_held_to_is_the_served_model_s_not_another_listed_one(server):
    """A list of many models names each one's window: the one the harness sends its requests to is the one read."""
    server.bodies = {"/v1/models": _list({"id": "small", "context_length": 4096}, {"id": MODEL, "context_length": 65536},
                                         {"id": "large", "context_length": 1048576})}

    assert server_profile.read(server.address, model=MODEL).slot_context == 65536


def test_a_list_of_other_models_names_no_window_for_this_one(server):
    """Guard: when the list holds several models and none is the one used, no window is taken from it."""
    server.bodies = {"/v1/models": _list({"id": "small", "context_length": 4096}, {"id": "large", "context_length": 9})}

    assert server_profile.read(server.address, model=MODEL) is None


@pytest.mark.parametrize("value", ["32768", 0, -8192, None, True, 32768.5, {"tokens": 32768}, []],
                         ids=["text", "zero", "negative", "null", "a yes", "a fraction", "an object", "a list"])
def test_a_window_that_is_not_a_positive_whole_number_is_not_read(server, value):
    """Guard: an odd value is no window (holds on the old code, which read none of these places)."""
    server.bodies = {"/v1/models": _list({"id": MODEL, "max_model_len": value})}

    assert server_profile.read(server.address, model=MODEL) is None


def test_a_server_that_answers_nothing_useful_reads_as_before(server):
    """Guard: a server whose list names no window (the OpenAI-compatible minimum) still has no profile."""
    server.bodies = {"/v1/models": _list({"id": MODEL, "object": "model", "created": 1, "owned_by": "server"})}

    assert server_profile.read(server.address, model=MODEL) is None
    assert server_profile.record() is None


def test_the_server_s_own_props_win_over_its_model_list(server):
    """Guard: the more specific report stands (holds on the old code by design)."""
    server.bodies = {"/props": {"total_slots": 2, "default_generation_settings": {"n_ctx": 16384}},
                     "/v1/models": _list({"id": MODEL, "max_model_len": 32768})}

    profile = server_profile.read(server.address, model=MODEL)

    assert (profile.slots, profile.slot_context) == (2, 16384)


def test_a_published_window_wins_over_a_declared_one(monkeypatch, server):
    """The server's own word beats the operator's declaration, as it does for `/props`; a declared fact the server
    leaves unsaid (its slots) still fills in."""
    server.bodies = {"/v1/models": _list({"id": MODEL, "max_model_len": 32768})}
    monkeypatch.setenv("MODEL_SERVER_SLOT_CONTEXT", "8192")
    monkeypatch.setenv("MODEL_SERVER_SLOTS", "4")

    profile = server_profile.read(server.address, model=MODEL)

    assert (profile.slots, profile.slot_context, profile.declared) == (4, 32768, ("slots",))


def test_a_hosted_provider_s_list_is_not_read(monkeypatch, server):
    """Guard: a hosted provider is never read for capacity (holds on the old code by design)."""
    server.bodies = {"/v1/models": _list({"id": MODEL, "max_model_len": 32768})}
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")

    assert server_profile.read(server.address, model=MODEL) is None
    assert server_profile.record() is None
    assert server.address + "/models" not in server.asked


def test_the_configured_window_is_held_to_the_window_the_server_publishes(server):
    server.bodies = {"/v1/models": _list({"id": MODEL, "max_model_len": 32768})}

    server_profile.record()

    assert context_budget.context_window({"MODEL_CONTEXT_WINDOW": "100000"}) == 32768


def test_a_large_published_window_lets_the_larger_window_apply(monkeypatch, server):
    monkeypatch.setenv("FEWER_REWRITES_ON_A_LARGE_WINDOW", "on")
    server.bodies = {"/v1/models": _list({"id": MODEL, "max_model_len": 131072})}

    server_profile.record()

    model = CompatibleChatOpenAI(model=MODEL, base_url=server.address, api_key="k", max_retries=0)
    assert large_window.applies(model) is True


def test_each_place_is_asked_at_most_once_a_reading(server):
    server.bodies = {"/info": {"model_id": MODEL, "max_total_tokens": 2048}}

    server_profile.record()
    server_profile.current()

    assert len(server.asked) == len(set(server.asked))
