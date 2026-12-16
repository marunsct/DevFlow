"""The record of a started run that left no product to score (Fable review 2026-12-16, C2).

    python start_record.py <out.json> <benchmark> <status> <stage> <reason> [<started_at>] [<transcript.jsonl>]

`loop.sh score` scores a run's product against the hidden tests. A run that failed or was cancelled before it wrote a
project had nothing to score, so it wrote no record, and every rate over `data/bench` was a rate over the runs that got
far enough: "13 of 14 delivered" was 13 of 15 starts. This writes the run's record anyway: `outcome` (failed or
cancelled), the `stage` it stopped in and the `reason` the run store kept, with the same provenance fields a scored
record carries (`started_at`, `harness_sha`, `mixed_versions`, `model`), and `unscored` so that no hidden-score figure
counts it. The scorecard, `loop.sh qualify` and `loop.sh taxonomy` count it as a start that delivered nothing.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
#: The statuses a run ends in without a delivery.
ENDED = ("failed", "cancelled")


def _score_module():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import score

    return score


def start_record(benchmark: str, status: str, stage: str = "", reason: str = "", started_at: str = "",
                 transcript: Path | None = None, model_last: str = "") -> dict:
    """The record of a run that ended `status` with no product. Raises ValueError for a status that is not an end
    without a delivery: a running or completed run is scored, never recorded this way."""
    status = str(status or "").strip().lower()
    if status not in ENDED:
        raise ValueError(f"a start record is for a run that ended {' or '.join(ENDED)}, not {status or 'no status'}")
    score = _score_module()
    reason = " ".join(str(reason or "").split()) or "the run store kept no reason"
    record = {
        "benchmark": str(benchmark),
        "outcome": status,
        "stage": str(stage or ""),
        "reason": reason,
        "product": None,
        "passed": 0,
        "failed": 0,
        "total": 0,
        "score": None,
        "unscored": True,
        "tests": [],
        "notes": [f"no product to score: the run ended {status}"
                  + (f" in {stage}" if stage else "") + f": {reason}"],
        "harness": {"status": status, "stage": str(stage or ""), "reason": reason, "completion_gaps": []},
        "completion_gaps": [],
        "verdict": "",
        "brief_mismatch": False,
        "false_acceptance": False,
        "silent_loss": False,
    }
    record.update(score.the_model(model_last))
    record.setdefault("model", None)
    record.update(score.the_run(started_at, transcript))
    return record


if __name__ == "__main__":
    out, benchmark, status, stage, reason = sys.argv[1:6]
    started = sys.argv[6] if len(sys.argv) > 6 else ""
    log = Path(sys.argv[7]) if len(sys.argv) > 7 and sys.argv[7].strip() else None
    model = sys.argv[8] if len(sys.argv) > 8 else ""
    try:
        written = start_record(benchmark, status, stage, reason, started, log, model)
    except ValueError as error:
        print(f"start record: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    Path(out).write_text(json.dumps(written, indent=2), encoding="utf-8")
    print(f"{benchmark}: no product to score; recorded as a start that ended {status}"
          + (f" in {written['stage']}" if written["stage"] else "") + f": {written['reason'][:300]}")
