"""`loop.sh effects` says what the fixer's paths yield per call and per visit, from the run's own records.

Measured over a window of runs (fixer review 2026-12-07, section 4 items 3 and 4): the rewrite path wrote 31% of all
fixer output and nothing said how many defects a rewrite call fixed; the candidates asked after a failed fix (three
calls a file) left a record only for a stuck defect; a fixing visit that wrote nothing, and a write whose after-write
check could not say, were not counted at all. Report-only lines; nothing in a run reads them.
"""
from __future__ import annotations

import os
import runpy
from pathlib import Path
from unittest import mock

from langchain_core.messages import ToolMessage

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "loop" / "effects.py"


def _report(records) -> list[str]:
    return runpy.run_path(str(SCRIPT))["effects"](records, "")


def _line(lines: list[str], words: str) -> str:
    return next(line for line in lines if words in line)


def _calls(stage: str, n: int) -> list[dict]:
    return [{"stage": stage, "kind": "model_response", "usage": {"output_tokens": 10}} for _ in range(n)]


def _ledger(stage: str, event: str, detail: str = "") -> dict:
    return {"stage": stage, "kind": "defect", "event": event, "detail": detail, "round": 1, "index": 0}


def test_the_rewrite_s_yield_is_read_per_call():
    records = [
        {"stage": "test_round_1", "kind": "defect", "event": "raised", "sprint": 0},
        *_calls("defect_fix_1_0", 2),
        _ledger("defect_fix_1_0", "rewrite reply", "changed: app/count.js"),
        _ledger("defect_fix_1_0", "rewrite reply", "unchanged: app/store.js"),
        _ledger("defect_fix_1_0", "fixed"),
        *_calls("defect_fix_1_1", 2),
        _ledger("defect_fix_1_1", "rewrite reply", "unchanged: app/list.js"),
        _ledger("defect_fix_1_1", "rewrite reply", "changed: app/list.js"),
        _ledger("defect_fix_1_1", "reverted"),
    ]

    line = _line(_report(records), "rewrite calls")

    assert line.split()[0] == "4"
    assert "1 defect(s) fixed" in line and "0.25 a call" in line and "2 sent the file back unchanged" in line


def test_fixing_visits_that_wrote_nothing_are_counted():
    records = [
        {"stage": "test_round_1", "kind": "defect", "event": "raised", "sprint": 0},
        *_calls("defect_fix_1_0", 5), _ledger("defect_fix_1_0", "left open"),
        *_calls("defect_fix_1_1", 1),
        {"stage": "defect_fix_1_1", "kind": "tool_call", "call_id": "w", "tool": "write_artifact", "args": {}},
        {"stage": "defect_fix_1_1", "kind": "tool_result", "call_id": "w", "content": "Wrote a.js (3 lines)."},
        _ledger("defect_fix_1_1", "fixed"),
    ]

    line = _line(_report(records), "fixing visits wrote no file")

    assert line.split()[0] == "1" and "of 2 visits" in line and "5 calls" in line and "left open 1" in line


def test_the_candidates_asked_after_a_failed_fix_are_recorded_with_their_calls_and_outcome(tmp_path, monkeypatch):
    """The fix stage's own record, as a run writes it, read back by the report."""
    import the_fix_stage

    from app.agents.specialists import SpecialistOutput
    from app.observability.transcript import read_transcript

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    # A node run on its own has no graph config to name its run by.
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "r")
    kept = SpecialistOutput(changed_files=["app/count.js"], tests=["t"])

    the_fix_stage.run(tmp_path, the_fix_stage.a_state(tmp_path, the_fix_stage.a_defect(fix_attempts=1)),
                      candidate_model=object(), candidate=kept)

    line = _line(_report(read_transcript("r")), "attempts after a failed fix given candidate rewrites")
    assert line.split()[0] == "1" and "1 answered by one" in line


def test_a_write_whose_after_write_check_could_not_say_is_recorded(tmp_path, monkeypatch):
    from app.graph import verify_after_write
    from app.observability import transcript

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    written = ToolMessage(content="Wrote app/main.py (12 lines).", tool_call_id="c1")
    with mock.patch.dict(os.environ, {"VERIFY_AFTER_WRITE": "on"}), \
            verify_after_write.watching("run-unsaid", "defect_fix_1_0", lambda: None):
        answered = verify_after_write.after_a_write("edit_artifact", written, "run-unsaid", "defect_fix_1_0")

    assert answered.content == "Wrote app/main.py (12 lines).", "the fixer is told nothing new"
    line = _line(_report(transcript.read_transcript("run-unsaid")), "after-write check could not say")
    assert line.split()[0] == "1" and "1 write(s)" in line
