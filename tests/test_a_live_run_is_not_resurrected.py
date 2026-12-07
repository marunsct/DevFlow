"""A run dispatched moments ago must not be judged abandoned.

`recover_orphaned_runs` decides liveness by asking the broker which task ids it
still knows about, and its own docstring names the danger of getting that wrong:
"guessing wrong here puts two writers on one thread". The guess was still
available to make, because a broker's answer can lag a task it has only just
handed to a pool child.

Measured on one run, 2026-09-21. Dispatched at 15:45:00 as task
`fce6686c`; the worker's startup sweep ran eleven seconds later while that task
was executing. `_live_task_ids()` did answer - so the "no worker replied" guard
did not fire - but the reply did not list the task. The run was marked failed
and resumed as `ed7d5341`, and then ran twice: two executions of one run
interleaving their stages into one workspace and one transcript, contending for
the same model server, with `specialist_ui_ux_0` and `tools_models` alternating
in a graph that cannot do that.

`updated_at` is the liveness signal that does not depend on inspect timing: a
run that has genuinely stopped goes quiet.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.server.manage import RECENTLY_TOUCHED_SECONDS, _touched_within


class _Record:
    def __init__(self, updated_at):
        self.updated_at = updated_at


def _ago(**kwargs) -> str:
    return (datetime.now(timezone.utc) - timedelta(**kwargs)).isoformat()


def _naive(seconds_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).replace(tzinfo=None).isoformat()


@pytest.mark.parametrize("updated_at, protected", [
    pytest.param(lambda: _ago(seconds=1), True, id="touched now"),
    pytest.param(lambda: _ago(seconds=11), True, id="the eleven-second window that lost a run"),
    pytest.param(lambda: _naive(5), True, id="a naive timestamp is read as utc"),
    pytest.param(lambda: _ago(seconds=RECENTLY_TOUCHED_SECONDS + 5), False, id="just past the window"),
    pytest.param(lambda: _ago(hours=3), False, id="long dead"),
    # Protected for ever is worse than judged: it can never be cleared.
    *[pytest.param(lambda value=value: value, False, id=f"undatable {value!r}") for value in (None, "", "x", 12345)],
])
def test_only_a_run_touched_within_the_window_is_protected(updated_at, protected):
    assert bool(_touched_within(_Record(updated_at()), RECENTLY_TOUCHED_SECONDS)) is protected


class TestTheSweepLooksAgain:
    """Skipping is only safe because something checks later.

    A run abandoned moments before the worker restarted is inside the grace
    window on the first pass. Without a second look it would stay `running` for
    ever, which is the state this sweep exists to clear.
    """

    def test_the_second_pass_cannot_take_the_worker_down(self, monkeypatch):
        """It runs on a daemon thread at startup; it may never raise."""
        from app.server import tasks

        monkeypatch.setattr(tasks, "_SWEEP_INTERVAL_SECONDS", 0)
        monkeypatch.setattr(tasks, "_SECOND_SWEEP_DELAY_SECONDS", 0)
        monkeypatch.setattr("app.server.manage._live_task_ids", lambda: {"abc"})

        calls: list[float] = []

        def _explode_on_the_second(dry_run=False, emit=print, grace_seconds=0):
            calls.append(grace_seconds)
            if len(calls) > 1:
                raise RuntimeError("the database went away")
            return 0

        monkeypatch.setattr(
            "app.server.manage.recover_orphaned_runs", _explode_on_the_second
        )

        tasks._sweep_for_abandoned_runs()  # must not raise

        assert len(calls) == 2
        assert all(grace >= 44 for grace in calls), "the sweep guesses, so both looks give a fresh run its grace"


def test_the_grace_covers_the_measured_race_and_no_more_than_a_minute():
    # The race measured: a sweep eleven seconds after a hand-off. Every deploy
    # into a live run restarts the worker and waits this grace twice over the
    # two looks, so a long one left the run idle minutes per deploy.
    assert 4 * 11 <= RECENTLY_TOUCHED_SECONDS <= 60
