"""A stuck defect's candidate fixes are sized to the model server's free slots, never to one run's cap less every run's
calls, and never by taking the share another live run has not used yet (deep review 2026-11-29 item 1).

Measured before it: `CANDIDATE_FIXES_WHEN_STUCK` was on in 18 runs and fired in none. Its room was the run's cap (2) less
every run's model calls in flight, so with a second run live - a call in flight 80% of the time - the room was 1 and no
two candidates fitted, while the server served 4 requests at once.
"""

from __future__ import annotations

from contextlib import ExitStack

import pytest

from app.graph import candidate_fixes_when_stuck
from app.models import call_gate, server_profile

ONE_FILE = ["src/notes.py"]


class _LiveRuns:
    """The run store, saying how many runs besides the asking one are executing."""

    def __init__(self, others: int) -> None:
        self.others = others

    def count_in_flight(self, excluding: str = "") -> int:
        return self.others


def _width(monkeypatch, tmp_path, *, slots: int | None, cap: int, others_live: int, calls: dict[str, int]) -> int:
    """`width` for a defect that failed twice, asked by `run-mine` while each run in `calls` has that many model calls
    in flight on the server."""
    from app.server import run_store

    monkeypatch.setenv("CANDIDATE_FIXES_WHEN_STUCK", "on")
    monkeypatch.setenv("MODEL_CALL_GATE_DIR", str(tmp_path / "gate"))
    monkeypatch.setattr(server_profile, "current", lambda: server_profile.ServerProfile(slots=slots))
    monkeypatch.setattr("app.graph.workflow.concurrent_requests", lambda: cap)
    monkeypatch.setattr(run_store.RunStore, "shared", classmethod(lambda cls: _LiveRuns(others_live)))
    with ExitStack() as calls_in_flight:
        for run, count in calls.items():
            monkeypatch.setattr(call_gate, "_this_run", lambda run=run: (run, "defect_fix_1_0"))
            for _ in range(count):
                calls_in_flight.enter_context(call_gate.a_model_call("http://models:4001/v1"))
        monkeypatch.setattr(call_gate, "_this_run", lambda: ("run-mine", "defect_fix_2_0"))
        return candidate_fixes_when_stuck.width(2, ONE_FILE)


def test_with_another_run_s_call_in_flight_two_candidates_fit_on_a_four_slot_server(monkeypatch, tmp_path):
    assert _width(monkeypatch, tmp_path, slots=4, cap=2, others_live=1, calls={"run-other": 1}) == 2


@pytest.mark.parametrize("others_live, calls, expected", [
    # The other run is live between two calls: its two slots stay its own.
    (1, {}, 2),
    # The other run uses its whole share, and this run has a fixer of its batch in flight: one slot is left.
    (1, {"run-other": 2, "run-mine": 1}, 0),
    # The only run on the server: the idle slots are its, up to the most candidates asked.
    (0, {}, 3),
])
def test_the_candidates_never_take_the_share_of_another_live_run(monkeypatch, tmp_path, others_live, calls, expected):
    assert _width(monkeypatch, tmp_path, slots=4, cap=2, others_live=others_live, calls=calls) == expected


def test_a_server_that_reports_no_slots_gives_this_run_its_own_cap(monkeypatch, tmp_path):
    assert _width(monkeypatch, tmp_path, slots=None, cap=2, others_live=1, calls={"run-other": 2}) == 2
