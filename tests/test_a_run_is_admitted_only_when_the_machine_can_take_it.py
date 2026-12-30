"""A run is started or resumed only when memory is available where its commands run and a worker pool process
answers; a refusal says which, leaves the run as it was, and the boot sweep tries it again later.

Measured over one week: workers were killed for memory in the Docker VM (1.15 GB available of 10 GB with no run live,
the host beside it at 60 GB free), the boot sweep resumed killed runs straight back into the same shortage, and one run
was queued for hours on a worker whose pool had stopped growing. Every start was accepted; nothing said why the runs
did not move. The only gate was an operator's script in a scratch folder.
"""
from __future__ import annotations

import pytest

from app.server import admission, manage
from app.server.events import EventBus
from app.server.runner import RunConflict, WorkflowRunner


# --- the decision ----------------------------------------------------------------------------------------------------

def _refusal(memory: list[int | None], pool: bool | None = True) -> str:
    readings = iter(memory)
    return admission.refusal(read_memory=lambda: next(readings), ask_the_pool=lambda seconds: pool,
                             sleep=lambda seconds: None)


def test_memory_under_the_floor_on_two_readings_refuses_and_names_both(monkeypatch):
    monkeypatch.delenv("ADMISSION_MEMORY_FLOOR_MB", raising=False)

    why = _refusal([900, 1100])

    assert "900 MB and 1100 MB" in why and "1536 MB" in why


def test_one_low_reading_that_recovers_is_a_burst_and_admits(monkeypatch):
    monkeypatch.delenv("ADMISSION_MEMORY_FLOOR_MB", raising=False)

    assert _refusal([700, 2400]) == ""


def test_memory_that_cannot_be_read_refuses_nothing(monkeypatch):
    monkeypatch.delenv("ADMISSION_MEMORY_FLOOR_MB", raising=False)

    assert _refusal([None]) == ""


def test_a_pool_that_does_not_answer_refuses_and_says_so(monkeypatch):
    monkeypatch.setenv("ADMISSION_POOL_SECONDS", "20")

    why = _refusal([4000], pool=False)

    assert "no worker pool process answered within 20 s" in why


def test_a_pool_that_cannot_be_asked_refuses_nothing():
    assert _refusal([4000], pool=None) == ""


def test_the_floor_is_the_operator_s_to_declare(monkeypatch):
    monkeypatch.setenv("ADMISSION_MEMORY_FLOOR_MB", "500")

    assert _refusal([900]) == ""


def test_the_reading_is_memavailable_in_megabytes():
    meminfo = "MemTotal:       10221568 kB\nMemFree:          204800 kB\nMemAvailable:    1205248 kB\n"

    assert admission.available_mb(meminfo) == 1177


def test_a_pool_job_that_is_not_run_in_time_is_a_pool_that_does_not_answer(monkeypatch):
    from celery.exceptions import TimeoutError as CeleryTimeout

    from app.server import tasks

    class _Sent:
        def get(self, **_):
            raise CeleryTimeout("The operation timed out.")

        def forget(self):
            pass

    monkeypatch.setattr(tasks.admission_ping, "apply_async", lambda **_: _Sent())

    assert admission.a_pool_process_answers(1) is False


# --- start, resume and the boot sweep --------------------------------------------------------------------------------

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


@pytest.fixture
def short_of_memory(monkeypatch):
    """Where commands run: 800 MB available on every reading."""
    monkeypatch.delenv("ADMISSION_MEMORY_FLOOR_MB", raising=False)
    monkeypatch.setenv("ADMISSION_READING_GAP_SECONDS", "0")
    monkeypatch.setattr(admission, "read_memory_mb", lambda: 800)


@pytest.fixture
def a_pool_that_does_not_answer(monkeypatch):
    monkeypatch.setattr(admission, "read_memory_mb", lambda: 8000)
    monkeypatch.setattr(admission, "a_pool_process_answers", lambda seconds: False)


def _register(runner, run_id: str, **overrides):
    record = runner.register_run(
        run_id=run_id, thread_id=f"thread-{run_id}", document_names=["brief.md"],
        document_paths=["/tmp/brief.md"], owner="alice", tenant_id="acme",
    )
    for key, value in overrides.items():
        setattr(record, key, value)
    runner.run_store.save(record)
    return record


@pytest.mark.real_admission
async def test_a_start_on_a_pool_that_does_not_answer_is_refused_and_the_run_stays_created(
        runner, dispatched, a_pool_that_does_not_answer, tmp_path):
    from types import SimpleNamespace

    _register(runner, "run-new")

    with pytest.raises(RunConflict, match="no worker pool process answered"):
        await runner.start_run("run-new", SimpleNamespace(), SimpleNamespace(root_path=str(tmp_path)))

    assert runner.run_store.load("run-new").status == "created"
    assert dispatched == []


@pytest.mark.real_admission
async def test_a_resume_short_of_memory_is_refused_and_the_run_stays_failed(runner, dispatched, short_of_memory):
    _register(runner, "run-killed", status="failed", error="The worker running this run stopped.")

    with pytest.raises(RunConflict, match="800 MB and 800 MB"):
        await runner.resume_run("run-killed")

    assert runner.run_store.load("run-killed").status == "failed"
    assert dispatched == []


@pytest.mark.real_admission
def test_the_boot_sweep_short_of_memory_resumes_nothing_and_tries_again_later(
        runner, dispatched, short_of_memory, monkeypatch):
    from app.server import tasks

    _register(runner, "run-killed", status="failed", error="The worker running this run stopped.")
    monkeypatch.setattr(tasks, "_get_runner", lambda: runner)
    monkeypatch.setattr(manage, "_worker_ran_out_of_memory", lambda: False)
    manage._RESUMED_ON_START.clear()
    waiting: list[str] = []
    monkeypatch.setattr(manage, "_resume_when_the_model_answers", lambda run_id: waiting.append(run_id))

    manage.resume_runs_a_restart_abandoned(["run-killed"])

    assert runner.run_store.load("run-killed").status == "failed"
    assert dispatched == []
    assert waiting == ["run-killed"]
    manage._RESUMED_ON_START.clear()
