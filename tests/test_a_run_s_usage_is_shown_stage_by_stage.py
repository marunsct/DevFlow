"""A run's time, tokens and failures, stage by stage, from its transcript (plan BG.7).

The loop's audit scripts read the transcript inside the worker; the run page
could not, so where a run spent its hours was answered only by an operator
with a shell.

A request with no reply is timed against no later reply. Measured: a request the server dropped (or a pause
cancelled) was paired with the next reply in its stage, so the hours a run sat paused counted as waiting on the model
and the model pressure card read 7.8 tokens a second on a run whose replies came at several times that; a request
open when a host fault stopped a run was paired with the first reply after the resume 19 hours later (69,590 seconds
of model time, 3.3 tokens a second instead of about 90).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from app.observability import run_kpis, transcript
from app.observability.stage_usage import recent_calls, stage_usage

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "loop"


def _at(seconds: int) -> str:
    return f"2026-10-19T10:00:{seconds:02d}+00:00"


ENTRIES = [
    {"kind": "model_request", "stage": "architect", "at": _at(0)},
    {"kind": "model_response", "stage": "architect", "at": _at(10), "text": "", "tool_calls": [{"name": "read_file"}],
     "usage": {"input_tokens": 1000, "output_tokens": 50, "input_token_details": {"cache_read": 800}}, "finish_reason": "tool_calls"},
    {"kind": "tool_call", "stage": "architect", "at": _at(11), "tool": "read_file", "call_id": "c1"},
    {"kind": "tool_result", "stage": "architect", "at": _at(11), "tool": "read_file", "call_id": "c1",
     "content": "`docs/spec.md` is in the project memory at the start of this conversation, whole and as it is now"},
    {"kind": "model_request", "stage": "architect", "at": _at(12)},
    {"kind": "model_response", "stage": "architect", "at": _at(40), "text": "", "tool_calls": [],
     "usage": {"input_tokens": 1100, "output_tokens": 20000}, "finish_reason": "length"},
    {"kind": "tool_call", "stage": "defect_fix_1_0", "at": _at(45), "tool": "run_terminal_command", "call_id": "c2"},
    {"kind": "tool_result", "stage": "defect_fix_1_0", "at": _at(46), "tool": "run_terminal_command", "call_id": "c2",
     "content": {"error": "Not running `ls`: reading is done for this stage"}},
    {"kind": "tool_call", "stage": "defect_fix_1_0", "at": _at(50), "tool": "write_artifact", "call_id": "c3"},
    {"kind": "tool_result", "stage": "defect_fix_1_0", "at": _at(51), "tool": "write_artifact", "call_id": "c3", "content": {"path": "a.py"}},
]


def test_each_stage_with_its_time_tokens_and_failures():
    architect, fix = stage_usage(ENTRIES)

    assert architect["stage"] == "architect"
    assert (architect["wall_seconds"], architect["model_seconds"], architect["model_calls"]) == (40.0, 38.0, 2)
    assert (architect["input_tokens"], architect["cached_tokens"], architect["output_tokens"]) == (2100, 800, 20050)
    assert (architect["lost_replies"], architect["redundant_reads"], architect["tool_failures"]) == (1, 1, 0)
    assert (fix["stage"], fix["tool_calls"], fix["tool_failures"], fix["wall_seconds"]) == ("defect_fix_1_0", 2, 1, 6.0)


def test_the_routes_answer_from_the_transcript(client, tmp_path: Path, monkeypatch):
    brief = tmp_path / "brief.md"
    brief.write_text("A product")
    with open(brief, "rb") as handle:
        run_id = client.post("/api/runs", files=[("files", ("brief.md", handle, "text/plain"))]).json()["run_id"]
    monkeypatch.setattr(transcript, "read_transcript", lambda run, kinds=None: ENTRIES)
    monkeypatch.setattr(transcript, "render_transcript", lambda run, kinds=None: "[10:00:00] --> model\n")

    usage = client.get(f"/api/runs/{run_id}/usage").json()
    assert [row["stage"] for row in usage["stages"]] == ["architect", "defect_fix_1_0"]

    download = client.get(f"/api/runs/{run_id}/transcript")
    assert download.status_code == 200 and download.text.startswith("[10:00:00]")
    assert "attachment" in download.headers["content-disposition"]


def test_the_last_hour_of_calls_with_their_context_and_pace():
    from app.observability.stage_usage import recent_calls

    calls = recent_calls(ENTRIES)

    assert [(c["stage"], c["input_tokens"], c["output_tokens"], c["seconds"]) for c in calls] == [
        ("architect", 1000, 50, 10.0), ("architect", 1100, 20000, 28.0),
    ]


def test_calls_older_than_the_hour_are_left_out():
    from datetime import datetime, timezone

    from app.observability.stage_usage import recent_calls

    later = datetime(2026, 10, 19, 11, 0, 30, tzinfo=timezone.utc)
    assert [c["output_tokens"] for c in recent_calls(ENTRIES, now=later)] == [20000]


#: A request the server dropped, three hours paused, then asked again and answered in ten seconds.
ERRORED = [
    {"kind": "model_request", "stage": "review", "at": "2026-01-01T00:00:00+00:00"},
    {"kind": "model_error", "stage": "review", "at": "2026-01-01T00:00:40+00:00", "error": "502 lost connection"},
    {"kind": "model_request", "stage": "review", "at": "2026-01-01T03:00:00+00:00"},
    {"kind": "model_response", "stage": "review", "at": "2026-01-01T03:00:10+00:00",
     "usage": {"input_tokens": 100, "output_tokens": 500}},
]


def test_a_request_that_errored_is_not_paired_with_a_later_reply():
    assert stage_usage(ERRORED)[0]["model_seconds"] == 10.0
    assert recent_calls(ERRORED)[0]["seconds"] == 10.0
    # The run spans 3 h 0 min 10 s; the model was asked and answered for 10 s of it.
    assert run_kpis.kpis(ERRORED)["model_busy_share"] < 0.01


def test_a_new_segment_drops_the_requests_the_old_one_left_open() -> None:
    entries = [
        {"at": "2026-11-07T16:45:00+00:00", "stage": "technical_lead", "kind": "model_request"},
        {"at": "2026-11-07T16:45:20+00:00", "stage": "technical_lead", "kind": "model_response",
         "usage": {"output_tokens": 2000}},
        {"at": "2026-11-07T16:45:23+00:00", "stage": "technical_lead", "kind": "model_request"},  # never answered
        {"at": "2026-11-08T12:05:12+00:00", "stage": "", "kind": "provenance"},
        {"at": "2026-11-08T12:05:12+00:00", "stage": "technical_lead", "kind": "model_request"},
        {"at": "2026-11-08T12:05:32+00:00", "stage": "technical_lead", "kind": "model_response",
         "usage": {"output_tokens": 2000}},
    ]
    row = stage_usage(entries)[0]
    assert row["model_seconds"] == 40.0
    assert row["output_tokens"] / row["model_seconds"] == 100.0


def _timing_report(monkeypatch, tmp_path, capsys, records, paused_seconds=0.0) -> str:
    """`loop.sh timing` on `records`, with the run store's recorded pauses (a database) stood in for."""
    path = tmp_path / "run-x.jsonl"
    path.write_text("\n".join(json.dumps(record) for record in records) + "\n")
    monkeypatch.setattr(sys, "argv", ["run_timing.py"])
    spec = importlib.util.spec_from_file_location("run_timing_usage", SCRIPTS / "run_timing.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.glob, "glob", lambda pattern: [str(path)])
    monkeypatch.setattr(module, "paused_seconds_of", lambda records: paused_seconds)
    module.analyse("run-x")
    return capsys.readouterr().out


def test_the_timing_report_closes_an_errored_request(monkeypatch, tmp_path, capsys):
    said = _timing_report(monkeypatch, tmp_path, capsys, ERRORED)

    assert "model busy 0 min (0%)" in said and "throughput: 50 output tok/s" in said


def test_the_timing_report_says_how_much_of_the_wall_was_paused(monkeypatch, tmp_path, capsys):
    """HR2.Q.10, measured: three of one day's five longest "stages" read from wall clock were deploy gaps."""
    said = _timing_report(monkeypatch, tmp_path, capsys, ERRORED, paused_seconds=3600.0)

    assert "paused 60 min for deploys" in said and "working 120 min" in said
