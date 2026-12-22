"""A model server that publishes neither slots nor a per-slot window takes the operator's declared ones.

The harness reads a server's capacity (how many requests it serves at once, and how many tokens each holds) from what
the server publishes. An engine that publishes it in no form the harness reads answered every capacity question with
"unknown", so every behaviour sized from those facts (runs at once, the per-request window, the larger window on
large slots) stayed off on it, whatever the operator knew of the server. `MODEL_SERVER_SLOTS` and
`MODEL_SERVER_SLOT_CONTEXT` declare the facts for the default endpoint: a fact the server itself reports wins, unset or
unusable values change nothing, and a hosted API is never given them.
"""
from __future__ import annotations

import io
import json
import urllib.error
import uuid

import pytest

from app.agents import large_window
from app.models import CompatibleChatOpenAI, server_profile
from app.server.runner import _max_concurrent_runs

#: The real reader: the suite's conftest replaces `read` for every test so none reads a developer's own server.
REAL_READ = server_profile.read

RUNS_SWITCH = "RUNS_SIZED_FROM_SERVER_SLOTS"
WINDOW_SWITCH = "FEWER_REWRITES_ON_A_LARGE_WINDOW"
DECLARED = ("MODEL_SERVER_SLOTS", "MODEL_SERVER_SLOT_CONTEXT")


class _ModelServer:
    """A hand-written spy at the HTTP edge: an OpenAI-compatible server that answers 404 to every capacity endpoint
    unless given `props` to publish."""

    def __init__(self) -> None:
        self.props: object = None
        self.down = False
        self.asked: list[str] = []

    def urlopen(self, request, timeout=None):
        url = request.full_url
        self.asked.append(url)
        if self.down:
            raise OSError("connection refused")
        if url.endswith("/props") and self.props is not None:
            return io.BytesIO(json.dumps(self.props).encode())
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)


@pytest.fixture
def server(monkeypatch, tmp_path):
    """The default endpoint at an address no other test uses, a local provider, nothing declared or set by hand."""
    address = f"http://model-{uuid.uuid4().hex[:10]}:8000/v1"
    monkeypatch.setenv("OPENAI_BASE_URL", address)
    monkeypatch.setenv("LLM_PROVIDER", "local")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    for name in ("MAX_CONCURRENT_RUNS", "CELERY_CONCURRENCY", "SWITCH_OVERRIDES_FROM_SETTINGS", "OPENAI_ENDPOINT_KIND",
                 RUNS_SWITCH, WINDOW_SWITCH, *DECLARED):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(server_profile, "read", REAL_READ)
    spy = _ModelServer()
    spy.address = address
    monkeypatch.setattr(server_profile.urllib.request, "urlopen", spy.urlopen)
    server_profile.forget()
    yield spy
    server_profile.forget()


@pytest.mark.parametrize("pool, limit", [("", 8), ("6", 6)], ids=["no pool known", "held to the worker's pool"])
def test_declared_slots_size_runs_at_once_on_a_server_that_publishes_none(monkeypatch, server, pool, limit):
    monkeypatch.setenv(RUNS_SWITCH, "on")
    monkeypatch.setenv("MODEL_SERVER_SLOTS", "8")
    if pool:
        monkeypatch.setenv("CELERY_CONCURRENCY", pool)

    assert _max_concurrent_runs() == limit


def test_with_nothing_declared_a_server_that_publishes_none_keeps_no_limit(monkeypatch, server):
    """Guard: today's behaviour while the settings are unset (holds on the old code by design)."""
    monkeypatch.setenv(RUNS_SWITCH, "on")

    assert _max_concurrent_runs() == 0


def test_slots_the_server_reports_win_over_declared_ones(monkeypatch, server):
    server.props = {"total_slots": 4, "model_path": "/models/m-Q8_0.gguf"}
    monkeypatch.setenv(RUNS_SWITCH, "on")
    monkeypatch.setenv("MODEL_SERVER_SLOTS", "8")
    monkeypatch.setenv("MODEL_SERVER_SLOT_CONTEXT", "16384")

    profile = server_profile.read(server.address)

    assert (profile.slots, profile.slot_context) == (4, 16384)
    assert _max_concurrent_runs() == 4


def test_a_hosted_api_is_never_given_declared_facts(monkeypatch, server):
    """Guard: a hosted provider reads as before, declared settings or not (holds on the old code by design)."""
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("MODEL_SERVER_SLOTS", "8")
    monkeypatch.setenv("MODEL_SERVER_SLOT_CONTEXT", "200000")

    assert server_profile.read(server.address) is None
    assert server_profile.record() is None


def test_declared_facts_are_the_default_endpoint_s_alone(monkeypatch, server):
    """Guard: another server (a role's own) is not described by what was declared for the default one."""
    monkeypatch.setenv("MODEL_SERVER_SLOTS", "8")

    assert server_profile.read(f"http://other-{uuid.uuid4().hex[:10]}:9000/v1") is None


def test_a_server_that_does_not_answer_is_not_given_declared_facts(monkeypatch, server):
    """Guard: a server that is down still reads as down, so its check still says it stopped answering."""
    server.down = True
    monkeypatch.setenv("MODEL_SERVER_SLOTS", "8")

    assert server_profile.read(server.address) is None


def _model(address: str) -> CompatibleChatOpenAI:
    return CompatibleChatOpenAI(model="m", base_url=address, api_key="k", max_retries=0)


@pytest.mark.parametrize("slot, applies", [("131072", True), ("131071", False)], ids=["at the size", "below it"])
def test_a_declared_slot_window_lets_the_large_window_apply_on_a_server_that_publishes_none(
        monkeypatch, server, slot, applies):
    monkeypatch.setenv(WINDOW_SWITCH, "on")
    monkeypatch.setenv("MODEL_SERVER_SLOT_CONTEXT", slot)

    server_profile.record()

    assert large_window.applies(_model(server.address)) is applies


@pytest.mark.parametrize("value", ["eight", "0", "-4", "", "  "])
def test_a_declaration_that_is_not_a_positive_number_changes_nothing(monkeypatch, server, value):
    """Guard: an unusable value is no declaration (holds on the old code by design)."""
    monkeypatch.setenv(RUNS_SWITCH, "on")
    monkeypatch.setenv(WINDOW_SWITCH, "on")
    monkeypatch.setenv("MODEL_SERVER_SLOTS", value)
    monkeypatch.setenv("MODEL_SERVER_SLOT_CONTEXT", value)

    assert _max_concurrent_runs() == 0
    assert server_profile.record() is None
    assert large_window.applies(_model(server.address)) is False
