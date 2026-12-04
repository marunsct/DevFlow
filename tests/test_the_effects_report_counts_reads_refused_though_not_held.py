"""`loop.sh effects` reports, as a standing figure, the reads refused although the request did not hold their text
(LF.2042).

The external review verification of 2026-12-04 counted them by hand over 60 transcripts: 86 of 142 reads refused with
the read tool withheld whole were of text the request did not hold. Nothing in the audit showed it. The figure is read
from the refusals' own words in the run's tool results, so a stored transcript gives it as a live one does: the
stored records here are in the shape the transcript writes, with the refusals as the harness words them.
"""
from __future__ import annotations

import json
import runpy
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "loop" / "effects.py"
STORED = Path(__file__).resolve().parent / "captured" / "transcript-reads-refused-while-withheld.jsonl"


def _report(records: list[dict]) -> str:
    return "\n".join(runpy.run_path(str(SCRIPT))["effects"](records, ""))


def _stored() -> list[dict]:
    return [json.loads(line) for line in STORED.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_a_stored_transcript_gives_the_reads_refused_though_not_held():
    """Five reads refused whole - three not held (two by the read tool, one by a command that only reads), one held in
    the conversation, one in the memory - one already run this visit, one at the bounds; a command withheld as a
    command, a writer refused and a read that ran are not counted."""
    report = _report(_stored())

    assert ("     4  LF.2042 reads refused though the request did not hold their text: 3 of 5 reads refused whole, "
            "1 already run this visit (a summary took them out); 1 more at the visit's bounds") in report


def test_reads_run_though_withheld_whole_are_counted_beside_the_others():
    report = _report(_stored())

    assert "1 run though withheld whole, the request not holding them (LF.2040)" in report


def test_a_run_with_no_read_refused_says_not_reached():
    report = _report([{"kind": "tool_result", "tool": "read_file", "content": "     1\tx = 1", "status": "success"}])

    assert "LF.2042 reads refused though the request did not hold their text: not reached" in report
