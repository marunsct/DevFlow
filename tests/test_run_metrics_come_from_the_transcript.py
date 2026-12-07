"""Run metrics reduced from the transcript, not held in a second table.

All of a run's tool calls, failures, repeats and latency are already in
`DATA_DIR/transcripts/<run_id>.jsonl`; a second table would give the harness two
records of the same facts and no way to tell which is right when they disagree.

The classification matters more than the counts. A refusal is the harness
stopping something bad, and counting it as a failure makes the number this
exists to drive down rise whenever a guard works. `scripts/audit_run.py` had
exactly that defect: six of one run's eight "costly failures" were guards,
and correcting it moved that run from 1.2% to 0.3%.
"""

from __future__ import annotations

import json

import pytest

from app.observability.transcript_metrics import (
    PREVENTED_DAMAGE,
    transcript_metrics,
)

ROWS = [
    {"kind": "model_request", "stage": "specialist_ui_ux_0"},
    {"kind": "tool_call", "stage": "specialist_ui_ux_0", "tool": "read_file",
     "call_id": "a", "args": {"file_path": "app.js"}},
    {"kind": "tool_result", "call_id": "a", "content": "contents"},
    # A repeat: same stage, same tool, same arguments.
    {"kind": "tool_call", "stage": "specialist_ui_ux_0", "tool": "read_file",
     "call_id": "b", "args": {"file_path": "app.js"}},
    {"kind": "tool_result", "call_id": "b", "content": "contents"},
    # A guard firing. Prevented damage, never a cost.
    {"kind": "tool_call", "stage": "specialist_ui_ux_0", "tool": "write_artifact",
     "call_id": "c", "args": {}},
    {"kind": "tool_result", "call_id": "c",
     "content": '{"error": "Refusing to write \'a.mjs\': Node cannot parse this file"}'},
    # A genuine failure.
    {"kind": "model_request", "stage": "test_round_0"},
    {"kind": "tool_call", "stage": "test_round_0", "tool": "edit_artifact",
     "call_id": "d", "args": {}},
    {"kind": "tool_result", "call_id": "d",
     "content": '{"error": "Could not find that text in \'app.js\'."}'},
]


def _metrics_of(rows, tmp_path, monkeypatch, run_id="run-1"):
    """Reduce a transcript file written in the shape the harness writes."""
    path = tmp_path / f"{run_id}.jsonl"
    if rows is not None:
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr("app.observability.transcript.transcript_path", lambda _run_id: path)
    return transcript_metrics(run_id)


def test_a_transcript_is_reduced_to_counts_with_guards_apart_from_failures(tmp_path, monkeypatch):
    metrics = _metrics_of(ROWS, tmp_path, monkeypatch)

    assert metrics["model_calls"] == 2
    assert metrics["tool_calls"] == 4
    assert metrics["tool_calls_by_kind"] == {"read_file": 2, "write_artifact": 1, "edit_artifact": 1}
    assert metrics["refusals_that_prevented_damage"] == 1
    assert metrics["failures_that_cost_the_run"] == 1
    assert metrics["failure_rate"] == 0.25
    assert metrics["identical_repeats_in_a_stage"] == 1
    assert [(s["tool"], s["count"]) for s in metrics["costly_failure_shapes"]] == [("edit_artifact", 1)]
    assert metrics["stages"] == 2
    assert metrics["model_calls_by_stage"]["specialist_ui_ux_0"] == 1


def test_the_same_call_in_two_stages_is_not_a_repeat(tmp_path, monkeypatch):
    rows = [
        {"kind": "tool_call", "stage": "one", "tool": "ls", "call_id": "x", "args": {}},
        {"kind": "tool_call", "stage": "two", "tool": "ls", "call_id": "y", "args": {}},
    ]
    assert _metrics_of(rows, tmp_path, monkeypatch)["identical_repeats_in_a_stage"] == 0


@pytest.mark.parametrize("rows", [None, []], ids=["missing", "empty"])
def test_a_missing_or_empty_transcript_gives_zeros_and_never_fails_the_run(tmp_path, monkeypatch, rows):
    out = _metrics_of(rows, tmp_path, monkeypatch, run_id="run-nothing")

    assert (out["run_id"], out["model_calls"], out["failure_rate"], out["repeat_rate"]) == (
        "run-nothing", 0, 0.0, 0.0)


class TestTheMarkersAreRealPhrases:
    """A fragment that stops matching moves a guard into the cost column."""

    def test_every_marker_is_emitted_by_a_tool(self):
        """Kept as a source check: provoking every refusal of three tools is not
        cheap, and a marker no tool emits silently reclassifies a guard."""
        import inspect
        import re

        from app.analysis import javascript_parse
        from app.tools import repository, sandbox

        source = "".join(inspect.getsource(m) for m in (repository, sandbox, javascript_parse))
        joined = re.sub(r'"\s*\n\s*"', "", source)

        missing = [mark for mark in PREVENTED_DAMAGE if mark not in joined]
        assert not missing, f"no tool emits these any more: {missing}"

    @pytest.mark.parametrize("refusal", [
        "Not running this again: it timed out the last time it ran here.",
        "`npm start` serves the app, and it runs until it is stopped.",
        "`apt-get install` installs system packages as root.",
    ])
    def test_the_sandbox_refusals_are_prevented_damage(self, refusal, tmp_path, monkeypatch):
        rows = [
            {"kind": "tool_call", "stage": "s", "tool": "run_terminal_command", "call_id": "a", "args": {}},
            {"kind": "tool_result", "call_id": "a", "content": json.dumps({"error": refusal})},
        ]

        out = _metrics_of(rows, tmp_path, monkeypatch)

        assert (out["refusals_that_prevented_damage"], out["failures_that_cost_the_run"]) == (1, 0)
