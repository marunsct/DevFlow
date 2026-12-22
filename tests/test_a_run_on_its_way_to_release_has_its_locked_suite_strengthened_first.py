"""LF.2347 is reached: with `LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK` on, a run heading to the release whose locked suite
last passed in full goes through the strengthening step first, on the way from any stage and on a resume; with the
switch off, or once the step has run, the release comes next as before."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import strengthened_before_lock as step
from app.acceptance import suite
from app.graph import workflow


def _a_run_heading_to_release(root: Path) -> dict:
    return {"stage": "release", "repository": SimpleNamespace(root_path=str(root))}


@pytest.fixture
def a_green_locked_suite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # The suite's own records stand in for a real run of it: locked, and its last measurement passing in full.
    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    monkeypatch.setattr(suite, "last_result", lambda root: {"ran": True, "passed": 7, "failed": 0, "at": "t1"})
    return tmp_path


def test_with_the_switch_on_the_release_waits_for_the_strengthening(
    a_green_locked_suite: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK", "on")

    assert workflow._route_from_stage(_a_run_heading_to_release(a_green_locked_suite)) == "strengthen_locked_suite"


def test_a_run_resumed_at_the_release_is_strengthened_first(
    a_green_locked_suite: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK", "on")

    assert workflow._entry_router(_a_run_heading_to_release(a_green_locked_suite)) == "strengthen_locked_suite"


def test_with_the_switch_off_the_release_comes_next(a_green_locked_suite: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK", "off")

    assert workflow._route_from_stage(_a_run_heading_to_release(a_green_locked_suite)) == "release"


def test_once_strengthened_the_release_comes_next(a_green_locked_suite: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK", "on")
    monkeypatch.setattr(step, "is_done", lambda root: True)

    assert workflow._route_from_stage(_a_run_heading_to_release(a_green_locked_suite)) == "release"


def test_the_compiled_graph_holds_the_strengthening_step() -> None:
    assert "strengthen_locked_suite" in workflow._NODE_NAMES
