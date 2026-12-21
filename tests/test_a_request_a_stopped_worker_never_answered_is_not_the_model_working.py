"""A request the worker never saw answered, because it stopped, is not "the model working" across the stop.

Measured on 2026-12-21: the host was off for about six hours with two runs mid-request. After the worker resumed, the
first new reply was paired with the oldest unanswered request, which made one "model call" of six hours; the silence
was excluded from the orphan gap, so both runs scored about 450 active minutes for about 70 of real work.
"""
from __future__ import annotations

from app.observability.run_kpis import kpis


def _records():
    return [
        {"at": "2026-12-21T00:00:00+00:00", "stage": "s", "kind": "model_request"},
        {"at": "2026-12-21T06:00:00+00:00", "stage": "s", "kind": "resumed"},
        {"at": "2026-12-21T06:00:10+00:00", "stage": "s", "kind": "model_request"},
        {"at": "2026-12-21T06:01:00+00:00", "stage": "s", "kind": "model_response",
         "usage": {"input_tokens": 100, "output_tokens": 10}},
    ]


def test_the_hours_a_stopped_worker_was_away_are_not_active_time():
    row = kpis(_records())
    assert row["orphan_gap_minutes"] == 360.0
    assert row["active_minutes"] < 5


def test_a_long_reply_that_was_answered_still_counts_as_the_model_working():
    records = [
        {"at": "2026-12-21T00:00:00+00:00", "stage": "s", "kind": "model_request"},
        {"at": "2026-12-21T00:12:00+00:00", "stage": "s", "kind": "model_response",
         "usage": {"input_tokens": 100, "output_tokens": 10}},
    ]
    assert kpis(records)["orphan_gap_minutes"] == 0.0
