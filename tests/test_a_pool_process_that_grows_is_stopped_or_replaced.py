"""One process of the worker does not take the memory of all the others.

Measured: one pool process grew from 0.6 GB to 3.2 GB in 8 seconds and the container was killed with six runs in it;
ten idle processes held 5.5 GB between them; type checkers started without a bound helped a live run's process to be
killed. Nothing held any of the three to a share of the container.
"""
from __future__ import annotations

import subprocess
import threading
import time

import pytest

from app.tools import resources

GB = 1024**3


def _container(limit: int, in_use: int = 0, cpus: int = 2) -> resources.ResourceState:
    return resources.ResourceState(memory_limit=limit, memory_in_use=in_use, memory_peak=None, oom_kills=0,
                                   cpus=cpus, pids_in_use=None)


# --- a process that kept too much is replaced when its task ends ---

def test_the_idle_processes_of_a_pool_share_half_the_container():
    assert resources.most_a_pool_process_keeps(_container(8 * GB), 8) == GB // 2


def test_a_small_share_still_leaves_room_for_the_loaded_application():
    assert resources.most_a_pool_process_keeps(_container(2 * GB), 10) == 384 * 1024**2


def test_an_operator_s_bound_is_taken_as_declared(monkeypatch):
    monkeypatch.setenv("CELERY_MAX_MEMORY_PER_CHILD_MB", "700")

    assert resources.most_a_pool_process_keeps(_container(8 * GB), 8) == 700 * 1024**2


def test_there_is_no_bound_where_the_container_s_memory_is_not_known():
    assert resources.most_a_pool_process_keeps(_container(None), 10) == 0  # type: ignore[arg-type]


def test_the_worker_is_started_with_the_bound():
    """In a process of its own: the setting is read when the worker's module is loaded."""
    import os
    import sys

    found = subprocess.run(
        [sys.executable, "-c", "from app.server.tasks import celery_app; print(celery_app.conf.worker_max_memory_per_child)"],
        capture_output=True, text=True, env={**os.environ, "CELERY_MAX_MEMORY_PER_CHILD_MB": "700"})

    assert found.stdout.split()[-1:] == [str(700 * 1024)]


# --- a process that grows while it works fails its own stage ---

def test_a_stage_whose_process_outgrew_its_share_fails_with_the_reason():
    from app.server import growth_guard

    ended_with: list[BaseException] = []

    def stage() -> None:
        try:
            growth_guard.watch(10, read=lambda: 0, sleep=lambda _s: time.sleep(0.01))  # application code that never ends
        except growth_guard.GrewTooLarge as exc:
            ended_with.append(exc)

    worker = threading.Thread(target=stage)
    worker.start()
    stopped = growth_guard.stop_the_work(3 * GB, GB)
    worker.join(5)

    assert stopped == [worker.name]
    assert "grew past what one run may hold" in str(ended_with[0])


def test_work_that_catches_every_error_is_stopped_too_and_its_stage_fails_as_any_failure_does():
    """Measured: the stop was swallowed twenty times out of twenty by checks that catch everything and go on."""
    from langgraph.graph import END, START, StateGraph

    from app.server import growth_guard

    started = threading.Event()

    def a_check_that_never_raises() -> None:
        try:
            growth_guard.watch(10, read=lambda: 0, sleep=lambda _s: time.sleep(0.01), looks=3)
        except Exception:  # noqa: BLE001 - what is tested: this must not hold it
            pass

    def stage(state: dict) -> dict:
        started.set()
        ends = time.monotonic() + 20
        while time.monotonic() < ends:
            a_check_that_never_raises()
        return {}

    graph = StateGraph(dict)
    graph.add_node("stage", growth_guard.fails_its_stage(stage))
    graph.add_edge(START, "stage")
    graph.add_edge("stage", END)
    ended_with: list[BaseException] = []

    def run() -> None:
        try:
            graph.compile().invoke({"a": 1})
        except Exception as exc:  # noqa: BLE001 - as the runner catches it
            ended_with.append(exc)

    worker = threading.Thread(target=run)
    worker.start()
    started.wait(5)
    growth_guard.stop_the_work(3 * GB, GB)
    worker.join(10)

    assert not worker.is_alive()
    assert isinstance(ended_with[0], MemoryError) and "grew past what one run may hold" in str(ended_with[0])


def test_an_idle_thread_is_left_alone():
    from app.server import growth_guard

    done = threading.Event()
    idle = threading.Thread(target=done.wait)
    idle.start()
    stopped = growth_guard.stop_the_work(3 * GB, GB)
    done.set()
    idle.join(5)

    assert idle.name not in stopped


def test_memory_that_stays_high_is_acted_on_once_until_it_grows_again():
    from app.server import growth_guard

    held = iter([90, 101, 110, 120, 130, 140])
    acted: list[int] = []

    growth_guard.watch(100, read=lambda: next(held), act=lambda now, _bound: acted.append(now), sleep=lambda _s: None,
                       looks=6)

    assert acted == [101, 130]


# --- the harness's own checkers ---

@pytest.fixture
def started(monkeypatch, tmp_path):
    """The commands the harness's own checks start, and the environment of each."""
    from app.analysis import javascript_parse

    seen: list[dict] = []

    def run(argv, **given):
        seen.append(given.get("env") or {})
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(javascript_parse.subprocess, "run", run)
    monkeypatch.setattr(javascript_parse.shutil, "which", lambda _name: "/bin/node")
    return seen


def _check(tmp_path) -> None:
    from app.analysis import javascript_parse

    javascript_parse.parse_error(tmp_path / "a.mjs", "const a = 1;\n")


def test_a_checker_runs_with_a_heap_of_a_share_of_the_container(started, tmp_path, monkeypatch):
    monkeypatch.setattr(resources, "read_resource_state", lambda: _container(8 * GB))

    _check(tmp_path)

    assert [env.get("NODE_OPTIONS") for env in started] == ["--max-old-space-size=1024"]


def test_a_checker_is_not_started_in_a_container_that_is_full(started, tmp_path, monkeypatch):
    monkeypatch.setattr(resources, "read_resource_state", lambda: _container(8 * GB, in_use=8 * GB - 1024**2))

    _check(tmp_path)

    assert started == []


def test_no_more_checkers_run_at_once_than_there_are_processors(tmp_path, monkeypatch):
    from app.tools import own_tools

    monkeypatch.setattr(own_tools, "_folder", lambda: tmp_path / "places")
    monkeypatch.setattr(resources, "read_resource_state", lambda: _container(8 * GB, cpus=2))

    with own_tools.room_for_one(0), own_tools.room_for_one(0):
        with pytest.raises(own_tools.NoRoom):
            with own_tools.room_for_one(0):
                pass
    with own_tools.room_for_one(0) as env:
        assert env


# --- a registry's document longer than one read ---

def test_a_package_whose_document_is_cut_short_is_still_looked_up():
    """Measured: one project's document passed the 8 MB a read takes, and every lookup of it failed, seven times."""
    from app.tools import package_registry

    cut = (b'{"info": {"version": "2.41.1", "summary": "Core of a validator", "requires_python": ">=3.9"}, '
           b'"releases": {"2.0.0": [{"filename": "core-2.0.0-cp39')

    found = package_registry._pypi("core", lambda _url: (200, cut))

    assert (found["version"], found["needs_runtime"]) == ("2.41.1", {"python": ">=3.9"})
