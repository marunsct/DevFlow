"""A run stopped before its first checkpoint is resumed by starting it from its brief.

Measured: a run whose worker was lost before its first stage had written a checkpoint was resumed by orphan recovery
as every run is, from its last checkpoint. There was none, so the graph was given no input and failed, and the run was
never built. Every run killed in its first minute was lost the same way.
"""
from __future__ import annotations

import pytest
from langgraph.checkpoint.base import empty_checkpoint

from app.server.events import EventBus
from app.server.runner import WorkflowRunner


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.redis_client import reset_clients

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    return WorkflowRunner(EventBus(), run_store=run_store)


@pytest.fixture
def dispatched(monkeypatch):
    calls = []

    class _AsyncResult:
        id = "task-2"

    import app.server.tasks as tasks_module

    monkeypatch.setattr(tasks_module.execute_workflow_run, "delay", lambda **kw: calls.append(kw) or _AsyncResult())
    return calls


def _a_failed_run(runner, run_id: str):
    record = runner.register_run(
        run_id=run_id, thread_id=f"thread-{run_id}", document_names=["brief.md"],
        document_paths=["/tmp/brief.md"], owner="alice", tenant_id="acme",
    )
    record.status = "failed"
    record.error = "The worker running this run stopped."
    runner.run_store.save(record)
    return record


async def test_a_failed_run_with_no_checkpoint_is_dispatched_as_a_start(runner, dispatched):
    _a_failed_run(runner, "run-early")

    await runner.resume_run("run-early")

    [call] = dispatched
    assert call["resume"] is False
    assert runner.run_store.load("run-early").status == "running"


async def test_a_failed_run_with_a_checkpoint_is_still_resumed_from_it(runner, dispatched):
    record = _a_failed_run(runner, "run-later")
    runner.checkpointer.put({"configurable": {"thread_id": record.thread_id, "checkpoint_ns": ""}},
                            empty_checkpoint(), {"source": "loop", "step": 3}, {})

    await runner.resume_run("run-later")

    [call] = dispatched
    assert call["resume"] is True
