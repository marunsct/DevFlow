"""Runs are bounded at dispatch, so two do not contend for one model server.

Item 6 of Part III of the hardening plan (`docs/improvement-plan.md §E1`), and the gate on Part I's
item 2. Nothing bounded this: `_dispatch` handed every run to Celery, which
accepted the message and held it, so a second run looked started and was in
fact competing.

Observed on 2026-09-20: orphan recovery resumed one run at the moment another
run was started, and both executed against a model server that answers one
request at a time. Throughput halved and the 524 rate rose.

Part I's item 2 derives a request timeout from a measured generation rate. A
probe run on a contended server measures a rate the run will not see, so that
item cannot land until this one has.
"""

from __future__ import annotations

import pytest

from app.server.runner import RunQueueFull, _max_concurrent_runs


@pytest.mark.parametrize("value, limit", [(None, 0), ("   ", 0), ("2", 2), ("two", 0)],
                         ids=["unset is off", "blank is off", "a number", "nonsense is ignored rather than fatal"])
def test_the_setting_is_read_and_a_malformed_one_never_stops_a_run(monkeypatch, value, limit):
    monkeypatch.delenv("MAX_CONCURRENT_RUNS", raising=False)
    if value is not None:
        monkeypatch.setenv("MAX_CONCURRENT_RUNS", value)
    assert _max_concurrent_runs() == limit


def test_the_setting_is_read_on_every_call_not_captured_at_import(monkeypatch):
    """Raising it is the answer to a full queue; that must not need a restart."""
    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "1")
    assert _max_concurrent_runs() == 1
    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "4")
    assert _max_concurrent_runs() == 4


class _Store:
    def __init__(self, in_flight):
        self._in_flight = in_flight
        self.task_ids = []

    def count_in_flight(self, excluding=""):
        if isinstance(self._in_flight, Exception):
            raise self._in_flight
        return self._in_flight

    def set_task_id(self, run_id, task_id):
        self.task_ids.append((run_id, task_id))


class _Runner:
    """Just the dispatch seam, with its real implementation."""

    from app.server.runner import WorkflowRunner

    _dispatch = WorkflowRunner._dispatch

    def __init__(self, store):
        self.run_store = store


@pytest.fixture
def dispatched(monkeypatch):
    sent = []

    class _Result:
        id = "task-1"

    class _Task:
        @staticmethod
        def delay(**kwargs):
            sent.append(kwargs)
            return _Result()

    import app.server.tasks as tasks

    monkeypatch.setattr(tasks, "execute_workflow_run", _Task)
    return sent


def test_a_run_dispatches_when_a_slot_is_free(monkeypatch, dispatched):
    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "2")
    runner = _Runner(_Store(in_flight=1))

    runner._dispatch("run-a", resume=False, decision_payload=None)

    assert len(dispatched) == 1


def test_a_run_is_refused_when_every_slot_is_taken(monkeypatch, dispatched):
    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "2")
    runner = _Runner(_Store(in_flight=2))

    with pytest.raises(RunQueueFull) as raised:
        runner._dispatch("run-b", resume=False, decision_payload=None)

    assert dispatched == [], "the message must not reach Celery"
    # The message has to say what to do about it.
    assert "2 of 2 run slots" in str(raised.value)
    assert "MAX_CONCURRENT_RUNS" in str(raised.value)


def test_no_limit_means_no_check(monkeypatch, dispatched):
    monkeypatch.delenv("MAX_CONCURRENT_RUNS", raising=False)
    store = _Store(in_flight=99)
    runner = _Runner(store)

    runner._dispatch("run-c", resume=False, decision_payload=None)

    assert len(dispatched) == 1


def test_a_store_that_cannot_count_still_dispatches(monkeypatch, dispatched):
    """A limit must never be the reason a run cannot start."""
    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "1")
    runner = _Runner(_Store(in_flight=RuntimeError("database is away")))

    runner._dispatch("run-d", resume=False, decision_payload=None)

    assert len(dispatched) == 1


def _registered(run_store, statuses: dict[str, str]):
    from app.server.events import EventBus
    from app.server.runner import WorkflowRunner

    runner = WorkflowRunner(EventBus(), run_store=run_store)
    for name, status in statuses.items():
        record = runner.register_run(run_id=name, thread_id=f"thread-{name}", document_names=["brief.md"],
                                     document_paths=["brief.md"], owner="alice", tenant_id="acme")
        record.status = status
        run_store.save(record)
    return runner


def test_only_running_occupies_a_slot(run_store):
    """A paused run has released its worker and is waiting on a human."""
    _registered(run_store, {"run-a": "running", "run-b": "paused", "run-c": "waiting_for_approval",
                            "run-d": "completed"})

    assert run_store.count_in_flight() == 1


def test_the_run_being_dispatched_does_not_take_a_slot_from_itself(run_store, monkeypatch, dispatched):
    """Its status is `running` before the dispatch: counted, a limit of four let only three runs execute."""
    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "4")
    runner = _registered(run_store, {name: "running" for name in ("run-a", "run-b", "run-c", "run-d")})

    runner._dispatch("run-d", resume=False, decision_payload=None)

    assert len(dispatched) == 1
    assert run_store.count_in_flight(excluding="run-d") == 3


def test_readiness_reports_the_count_and_a_full_pool_is_still_ready(client, run_store, monkeypatch):
    from app.server.events import EventBus
    from app.server.runner import WorkflowRunner
    from app.server.tasks import celery_app

    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "1")
    monkeypatch.setattr(celery_app.control, "ping", lambda timeout=1.0: [{"w": "pong"}])  # the broker's worker
    record = WorkflowRunner(EventBus(), run_store=run_store).register_run(
        run_id="run-1", thread_id="thread-1", document_names=["brief.md"], document_paths=["brief.md"],
        owner="alice", tenant_id="acme")
    record.status = "running"
    run_store.save(record)

    response = client.get("/api/health/ready")

    # Reported, never judged: a full pool is a healthy pool doing its job.
    assert response.status_code == 200
    assert response.json()["runs"] == {"in_flight": 1, "limit": 1}
