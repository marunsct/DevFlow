"""A run's budgets count its own work, not the time its model calls waited on the model, and a slower model gets more.

Found in the frozen week: with ten runs sharing one model server, about a third of every run was its model calls
queued behind other runs, and two runs whose products passed every hidden test were stopped as past their whole-run
budget. Now each call's time is split into work (its tokens at the model's own measured pace) and wait (the rest), the
wait comes off the clock, a model slower than the reference pace gets its budget that many times over, and a run stuck
far past its budget on the wall clock still stops - saying it waited on the model.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.graph import run_fit, sprint_time_budget

#: A green brief: a budget of 240 active minutes.
GREEN_MEASURES = {"criteria": 6, "interface": True, "routes": 4, "database_server": "", "page_service_accounts": False,
                  "stack": "supported"}
NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
#: The served model's own pace, seconds an output token, as its fastest calls show it.
OWN_PACE = 0.0135


@pytest.fixture
def transcript(monkeypatch, tmp_path):
    """Write this run's transcript from calls: (seconds the call took, output tokens), one after another in one stage,
    `between` seconds of the stage's own work after each; the last ends at `NOW`. Returns its wall minutes."""
    monkeypatch.setenv("SPRINT_TIME_BUDGET", "on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "r")
    (tmp_path / "data" / "transcripts").mkdir(parents=True)

    def written(calls: list[tuple[float, int]], *, between: float = 60) -> float:
        wall = sum(took + between for took, _ in calls)
        at = NOW - timedelta(seconds=wall)
        lines = []
        for number, (took, output) in enumerate(calls):
            stage = "technical_lead" if number == 0 else "specialist_backend_0"
            lines.append({"at": at.isoformat(), "run_id": "r", "stage": stage, "kind": "model_request",
                          "messages": [{"role": "human", "content": "go"}]})
            at += timedelta(seconds=took)
            lines.append({"at": at.isoformat(), "run_id": "r", "stage": stage, "kind": "model_response",
                          "text": 'said "usage": {"input_tokens": 9} in its text',
                          "usage": {"input_tokens": 3000, "output_tokens": output, "total_tokens": 3000 + output,
                                    "input_token_details": {"cache_read": 2000}},
                          "answered_by": "the served model", "finish_reason": "stop"})
            at += timedelta(seconds=between)
            lines.append({"at": at.isoformat(), "run_id": "r", "stage": stage, "kind": "tool_result"})
        (tmp_path / "data" / "transcripts" / "r.jsonl").write_text("\n".join(map(json.dumps, lines)) + "\n")
        return wall / 60

    return written


def _a_green_run(root) -> dict:
    return {"repository": SimpleNamespace(root_path=str(root)), "fit": run_fit.fit_of(GREEN_MEASURES),
            "sprint_plan": SimpleNamespace(sprints=[SimpleNamespace(goal="All of it", criteria=["AC-1"], in_scope=[])]),
            "current_sprint_index": 0, "sprint_attempts": []}


def _at_its_own_pace(count: int, output: int = 1000, pace: float = OWN_PACE) -> list[tuple[float, int]]:
    return [(output * pace, output)] * count


def test_a_run_whose_calls_waited_on_a_shared_server_is_not_stopped_for_the_wait(tmp_path, transcript):
    # 30 calls at the model's own pace, 25 that each waited ten minutes for the same 1000 tokens.
    wall = transcript(_at_its_own_pace(30) + [(600, 1000)] * 25)

    stop = run_fit.past_the_budget(_a_green_run(tmp_path), run_id="r", now=NOW)

    assert wall > 300
    assert stop is None


def test_a_sprint_s_clock_counts_its_own_work_not_the_wait(tmp_path, transcript):
    wall = transcript(_at_its_own_pace(30) + [(600, 1000)] * 25)

    budget = sprint_time_budget.measure(_a_green_run(tmp_path), run_id="r", now=NOW)

    # About 37 minutes of fast calls and their stages' work, and 25 x (13.5 s of tokens + 60 s of the stage's work).
    assert wall > 300
    assert budget is not None and 60 < budget.minutes < 80
    assert "waiting on the model" in budget.why(tmp_path)


def test_a_model_twice_as_slow_gets_twice_the_budget(tmp_path, transcript):
    # Every call at twice the reference pace, none waiting: 300 minutes of work for a green brief's 240.
    wall = transcript(_at_its_own_pace(60, output=10000, pace=2 * OWN_PACE), between=30)

    assert 295 < wall < 305
    assert run_fit.past_the_budget(_a_green_run(tmp_path), run_id="r", now=NOW) is None


def test_a_model_twice_as_slow_still_stops_past_twice_the_budget(tmp_path, transcript):
    transcript(_at_its_own_pace(100, output=10000, pace=2 * OWN_PACE), between=30)

    stop = run_fit.past_the_budget(_a_green_run(tmp_path), run_id="r", now=NOW)

    assert stop is not None
    assert "500 active minutes against 480" in stop["why"]
    assert stop["paced_minutes"] == pytest.approx(500, abs=1)


def test_the_same_work_at_the_reference_pace_stops_at_the_band_s_budget(tmp_path, transcript):
    transcript(_at_its_own_pace(60, output=20000), between=30)

    stop = run_fit.past_the_budget(_a_green_run(tmp_path), run_id="r", now=NOW)

    assert stop is not None and "300 active minutes against 240" in stop["why"]


def test_a_run_stuck_behind_a_hogged_server_still_stops_saying_it_waited_on_the_model(tmp_path, transcript):
    # 60 calls that each waited twenty minutes: over 1200 wall minutes, about 110 of the run's own work.
    wall = transcript(_at_its_own_pace(30) + [(1200, 1000)] * 60)

    stop = run_fit.past_the_budget(_a_green_run(tmp_path), run_id="r", now=NOW)

    assert wall > 2.5 * 240
    assert stop is not None
    assert "waited on the model" in stop["why"] and "ran past its whole-run budget" not in stop["why"]
    assert stop["active_minutes"] == pytest.approx(wall, abs=1)
    assert stop["waited_minutes"] > 1000 and stop["paced_minutes"] < 240


def test_what_the_paced_clock_says_avoids_the_banned_words(tmp_path, transcript):
    transcript(_at_its_own_pace(30) + [(1200, 1000)] * 60)

    stop = run_fit.past_the_budget(_a_green_run(tmp_path), run_id="r", now=NOW)
    budget = sprint_time_budget.measure(_a_green_run(tmp_path), run_id="r", now=NOW)

    assert stop is not None and budget is not None
    assert not BANNED.search(stop["why"]) and not BANNED.search(budget.why(tmp_path))


def test_calls_too_few_to_measure_a_pace_count_in_full(tmp_path, transcript):
    wall = transcript([(1200, 1000)] * 15)

    stop = run_fit.past_the_budget(_a_green_run(tmp_path), run_id="r", now=NOW)

    assert stop is not None and f"{wall:.0f} active minutes against 240" in stop["why"]
    assert stop["waited_minutes"] == 0
