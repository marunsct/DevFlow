"""How many runs go at once follows the slots the model server reports, behind a switch that ships off (LF.2326).

Measured over 17.5 hours on a server of two cards with four slots each: six runs at once kept 5.2 of its 8 slots busy
on average, and both cards were full for 1.4 of the 17.5 hours. The number of runs at once was one setting kept by
hand, below what the server serves, while llama.cpp-style servers name how many requests they serve at once in their
`/props` (`total_slots`).
"""
from __future__ import annotations

import io
import json
import uuid

import pytest

from app.models import server_profile
from app.observability import switch_firing
from app.observability.transcript import read_transcript
from app.server.runner import RunQueueFull, WorkflowRunner, _max_concurrent_runs

#: The real reader: the suite's conftest replaces `read` for every test so none reads a developer's own server.
REAL_READ = server_profile.read

SWITCH = "RUNS_SIZED_FROM_SERVER_SLOTS"


class _ModelServer:
    """A hand-written spy at the HTTP edge: a model server answering `/props` with `props`, recording every address."""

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
        raise OSError("no such endpoint")

    def props_asked(self) -> int:
        return sum(url.endswith("/props") for url in self.asked)


@pytest.fixture
def server(monkeypatch, tmp_path):
    """The default endpoint at an address no other test uses, a local provider, nothing set by hand."""
    monkeypatch.setenv("OPENAI_BASE_URL", f"http://model-{uuid.uuid4().hex[:10]}:8080/v1")
    monkeypatch.setenv("LLM_PROVIDER", "local")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    for name in ("MAX_CONCURRENT_RUNS", "CELERY_CONCURRENCY", "SWITCH_OVERRIDES_FROM_SETTINGS", SWITCH):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(server_profile, "read", REAL_READ)
    spy = _ModelServer()
    monkeypatch.setattr(server_profile.urllib.request, "urlopen", spy.urlopen)
    return spy


def _eight_slots(server: _ModelServer) -> None:
    server.props = {"total_slots": 8, "default_generation_settings": {"n_ctx": 131072},
                    "model_path": "/models/Qwen3.6-35B-A3B-IQ4_NL.gguf"}


class _Store:
    def __init__(self, in_flight: int) -> None:
        self.in_flight = in_flight

    def count_in_flight(self, excluding=""):
        return self.in_flight

    def set_task_id(self, run_id, task_id):
        pass


class _Runner:
    """Just the dispatch seam, with its real implementation."""

    _dispatch = WorkflowRunner._dispatch

    def __init__(self, in_flight: int) -> None:
        self.run_store = _Store(in_flight)


@pytest.fixture
def dispatched(monkeypatch):
    sent: list[dict] = []

    class _Result:
        id = "celery-1"

    class _Celery:
        @staticmethod
        def delay(**kwargs):
            sent.append(kwargs)
            return _Result()

    import app.server.tasks as tasks

    monkeypatch.setattr(tasks, "execute_workflow_run", _Celery)
    return sent


def test_with_the_switch_on_as_many_runs_go_at_once_as_the_server_has_slots(monkeypatch, server):
    _eight_slots(server)
    monkeypatch.setenv(SWITCH, "on")

    assert _max_concurrent_runs() == 8


def test_a_ninth_run_waits_on_a_server_of_eight_slots(monkeypatch, server, dispatched):
    _eight_slots(server)
    monkeypatch.setenv(SWITCH, "on")

    with pytest.raises(RunQueueFull) as raised:
        _Runner(in_flight=8)._dispatch("run-ninth", resume=False, decision_payload=None)

    assert dispatched == []
    assert "8 of 8 run slots" in str(raised.value)


def test_a_run_started_under_the_server_s_slots_leaves_the_switch_s_record(monkeypatch, server, dispatched):
    _eight_slots(server)
    monkeypatch.setenv(SWITCH, "on")

    _Runner(in_flight=7)._dispatch("run-eighth", resume=False, decision_payload=None)

    assert len(dispatched) == 1
    assert switch_firing.fired(read_transcript("run-eighth")) == [SWITCH]


def test_many_starts_ask_the_server_once(monkeypatch, server):
    _eight_slots(server)
    monkeypatch.setenv(SWITCH, "on")

    limits = [_max_concurrent_runs() for _ in range(5)]

    assert limits == [8] * 5
    assert server.props_asked() == 1


def test_runs_past_the_worker_s_pool_are_not_let_in_to_wait_in_its_queue(monkeypatch, server):
    """A run dispatched past the worker's pool waits in the broker looking started: the limit is held to the pool."""
    _eight_slots(server)
    monkeypatch.setenv(SWITCH, "on")
    monkeypatch.setenv("CELERY_CONCURRENCY", "6")

    assert _max_concurrent_runs() == 6


@pytest.mark.parametrize("answer", [
    "down",
    {"error": "Unexpected endpoint or method. (GET /props)"},
    {"total_slots": 0, "model_path": "/models/m.gguf"},
    {"total_slots": "eight", "model_path": "/models/m.gguf"},
], ids=["no answer", "an error body", "no slots", "slots that are not a number"])
def test_a_server_that_cannot_say_how_many_slots_it_has_keeps_today_s_limit(monkeypatch, server, answer):
    if answer == "down":
        server.down = True
    else:
        server.props = answer
    monkeypatch.setenv(SWITCH, "on")

    assert _max_concurrent_runs() == 0
    assert server.props_asked() == 1


@pytest.mark.parametrize("setting, limit", [
    ({SWITCH: "off"}, 0),
    ({SWITCH: "on", "MAX_CONCURRENT_RUNS": "3"}, 3),
    ({SWITCH: "on", "MAX_CONCURRENT_RUNS": "12"}, 12),
    ({SWITCH: "on", "LLM_PROVIDER": "anthropic"}, 0),
], ids=["switch off", "a lower hand-set number", "a higher hand-set number", "a hosted API"])
def test_the_server_is_not_asked_where_it_does_not_decide(monkeypatch, server, setting, limit):
    """Off, a number the owner set, or a hosted API: today's limit, and no request to the server.

    Guards for the promise that nothing changes until the owner turns the switch on: these hold on the code before
    the switch too, by design.
    """
    _eight_slots(server)
    for name, value in setting.items():
        monkeypatch.setenv(name, value)

    assert _max_concurrent_runs() == limit
    assert server.asked == []
