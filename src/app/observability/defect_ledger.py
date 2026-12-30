"""Each defect's life, in the run's transcript: raised, closed, fixed, left open, reverted.

What became of a defect was spread over the worker's log ("already fixed ...
closed without a fixer", "Reverted defect_fix_1_3"), the Sprint Record's
final status and the fixer's own transcript, and an audit stitched them
together by time. One `defect` record per event, keyed by round and index,
puts it in one place - `scripts/loop/defects.py` reads it back.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

#: Values that change from round to round: quoted strings and numbers. Not what a defect names in backticks - a route,
#: a file, a test, a change - which is what tells two defects apart. Measured on one run: with backticked names taken
#: out, six mutation findings of one file shared one id, the per-defect call cap summed their calls, and one was left
#: open at "64 calls" that five others had spent before it had a single fix stage.
_VARYING = re.compile(r"\"[^\"]*\"|'[^']*'|\d+")
_A_CRITERION = re.compile(r"\b(?:AC|CR)-\d+\b")
_THE_LINE_READS = re.compile(r"^The line reads: (.*)$", re.M)
_A_PLACE = re.compile(r"line \d+, column \d+")


def defect_id(defect: Any) -> str:
    """One defect's id across rounds (harness review F8): its source, owner, criteria and wording without the values
    that change from round to round. Measured: the ledger keyed defects by round and index, so a defect raised again
    in the next round was a new row, and no outcome KPI could follow one defect to its end."""
    # By its measured cause where it has one (deep review 2026-11-18, item 1.1): the same cause is the same defect
    # whatever its wording, and two causes worded alike are two.
    from app.sprint.cause import key_of

    keyed = key_of(defect)
    if keyed:
        return hashlib.sha1(f"cause|{keyed}".encode("utf-8", errors="replace")).hexdigest()[:10]
    description = str(getattr(defect, "description", "") or "")
    criteria = ",".join(sorted(set(_A_CRITERION.findall(description))))
    wording = " ".join(_VARYING.sub("_", _A_CRITERION.sub("", description)).split()).lower()[:300]
    # A changed line's own text tells apart two findings of one file whose line numbers are all that differ; the
    # number itself moves when a fix adds a line above it.
    # Where the text alone is the same - one statement repeated on several lines - its place tells them apart too.
    line = _THE_LINE_READS.search(str(getattr(defect, "reproduction_steps", "") or ""))
    place = _A_PLACE.search(description) if line else None
    key = "|".join((str(getattr(defect, "source", "") or ""), str(getattr(defect, "owner", "") or ""), criteria,
                    wording, " ".join(line.group(1).split()) if line else "", place.group(0) if place else ""))
    return hashlib.sha1(key.encode("utf-8", errors="replace")).hexdigest()[:10]


def note(event: str, stage: str, *, defect: Any = None, round_: int | None = None,
         index: int | None = None, detail: str = "", sprint: int | None = None, **fields: Any) -> None:
    """Record one event in this run's transcript, with any structured `fields` beside the usual ones. Never raises.

    A defect's outcome is followed by whether a lookup note shown to it since its last outcome helped (HK.4,
    `lookup_notes.outcome_seen`)."""
    key = ""
    try:
        from app.observability.transcript import _run_id_from_config, record

        key = defect_id(defect) if defect is not None else ""
        record(
            _run_id_from_config(), stage, "defect",
            event=event,
            defect_id=key,
            sprint=sprint,
            round=round_,
            index=index,
            source=str(getattr(defect, "source", "") or ""),
            owner=str(getattr(defect, "owner", "") or ""),
            description=" ".join(str(getattr(defect, "description", "") or "").split())[:300],
            detail=" ".join(str(detail or "").split())[:900],
            **fields,
        )
    except Exception:  # noqa: BLE001 - a ledger must never fail the stage it records
        pass
    if key:
        from app.observability import lookup_notes

        lookup_notes.outcome_seen(event, stage, defect, key)


def shown(stage: str, defect: Any, request: Any, *, round_: int | None = None, index: int | None = None,
          sprint: int | None = None) -> None:
    """Record what one fixer was shown: a fingerprint of its request, its size and its sections. Never raises.

    Deep review F9: the ledger held a defect's one-line description and outcome, not the request each fixer was
    given, so "why did the second try succeed" could not be answered from data.
    """
    try:
        text = request if isinstance(request, str) else "\n".join(
            str(part.get("text", "")) if isinstance(part, dict) else str(part) for part in (request or []))
        fingerprint = hashlib.sha1(text.encode("utf-8", errors="replace")).hexdigest()[:12]
        sections = [line.strip("- ").strip() for line in text.splitlines() if line.startswith(("---", "## "))]
        note("shown", stage, defect=defect, round_=round_, index=index, sprint=sprint,
             detail=f"fingerprint {fingerprint}; {len(text)} characters; sections: "
                    + ("; ".join(dict.fromkeys(sections)) or "none")[:300])
    except Exception:  # noqa: BLE001 - a ledger must never fail the stage it records
        pass


#: The events of a finding judged by its check, and of a work order's proof (plan item 3,
#: `REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS` and `WORK_ORDERS_PROVED_BEFORE_THE_REVIEW`,
#: `app.graph.findings_on_a_check`).
FINDING_CHECK_FAILS = "finding with a failing check"
FINDING_MADE_A_NOTE = "finding made a note"
CLOSED_BY_ITS_CHECK = "closed by its check"
ROUNDS_CHANGED_NOTHING = "rounds stopped: no test or check changed"
ORDER_NOT_PERFORMED = "work order not performed"


def finding_check_counts(records: Any) -> dict[str, Any]:
    """A run's count of findings judged by their checks, from its transcript records. Pure.

    Findings with a failing check, notes by reason, defects closed by their check, attempts whose fix rounds stopped
    because nothing changed, and work orders not performed, sent back or recorded."""
    counts: dict[str, Any] = {"failing check": 0, "notes": {}, "closed by check": 0, "rounds stopped": 0,
                              "orders sent back": 0, "orders recorded": 0}
    for row in records or ():
        if not isinstance(row, dict) or row.get("kind") != "defect":
            continue
        event = row.get("event")
        if event == FINDING_CHECK_FAILS:
            counts["failing check"] += 1
        elif event == FINDING_MADE_A_NOTE:
            reason = str(row.get("reason") or "unknown")
            counts["notes"][reason] = counts["notes"].get(reason, 0) + 1
        elif event == CLOSED_BY_ITS_CHECK:
            counts["closed by check"] += 1
        elif event == ROUNDS_CHANGED_NOTHING:
            counts["rounds stopped"] += 1
        elif event == ORDER_NOT_PERFORMED:
            counts["orders sent back" if row.get("outcome") == "sent back" else "orders recorded"] += 1
    return counts


__all__ = ["CLOSED_BY_ITS_CHECK", "FINDING_CHECK_FAILS", "FINDING_MADE_A_NOTE", "ORDER_NOT_PERFORMED",
           "ROUNDS_CHANGED_NOTHING", "defect_id", "finding_check_counts", "note", "shown"]
