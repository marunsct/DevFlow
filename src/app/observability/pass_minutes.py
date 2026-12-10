"""A run's model minutes split into the first pass and the second, the fixes' minutes by kind and outcome, and the
minutes spent reasoning, read from its transcript (Fable deep review 2026-12-10, B9).

Measured over fifteen runs: about half of all model time was a second pass (a specification revised after its review,
a suite sent back, fixes, re-plans, repeated reviews), half of the fixes' minutes ended with nothing measured as fixed,
and half of every model second was reasoning. None of it was in the ledger, so no change to any of them could be seen
from one run to the next. The ledger gets them as scalar columns.

How a call is placed, from records every run already writes:

- a call's seconds run from its request to its reply, the requests of one stage answered oldest first;
- a stage's kind is its name without its numbers (`acceptance_author_1` is `acceptance_author`);
- a kind's calls are one visit until another kind's call begins after the visit's last reply and ends before its
  next request: work done alone in between. Calls side by side interleave and stay one visit each;
- a kind's first visit in a sprint is the first pass; a later visit of it in that sprint is the second, and so is
  every call of a fixing, dispute or escalation stage, and a lead's plan after any fixing;
- a call's reasoning is its reasoning characters at four a token, as a share of its output tokens, of its seconds.

An estimate: two runs on one server stretch each other's calls. Read-only: nothing in a run reads it. Nothing here
names a language, a framework or a runner.
"""
from __future__ import annotations

import bisect
import re
from collections import Counter
from datetime import datetime
from typing import Any, Iterable

from app.observability.fixing_visits import visits as fixing_visits

#: Stage kinds whose every call is a second pass: work on something already made.
ALWAYS_SECOND = frozenset({"defect_fix", "fix", "defect_remediation", "acceptance_dispute", "escalation",
                           "code_review_after_escalation"})
#: Stage kinds that are a second pass once any fixing has run: the lead's plan is a re-plan then.
SECOND_AFTER_FIXING = frozenset({"technical_lead"})
#: How a fixing visit's outcome is named in its column; any other outcome is `other`.
OUTCOMES = {"fixed": "fixed", "left open": "left_open", "unverified": "unverified", "reverted": "reverted",
            "closed": "closed", "": "none"}

_NUMBERS = re.compile(r"(?:_\d+)+$")
_NOT_A_WORD = re.compile(r"[^a-z0-9]+")


def kind_of(stage: str) -> str:
    """A stage's kind: its name without the round, index or attempt numbers at its end."""
    return _NUMBERS.sub("", stage)


def _at(record: dict[str, Any]) -> float | None:
    try:
        return datetime.fromisoformat(str(record.get("at"))).timestamp()
    except (TypeError, ValueError):
        return None


def _calls(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each answered model call: its kind, sprint, start, end, and share of its output that was reasoning."""
    # Counted from the first sprint a record names: the records before it are that sprint's too.
    named: int | None = None
    sprint = 0
    opened: dict[str, list[tuple[float | None, int]]] = {}
    out: list[dict[str, Any]] = []
    for r in records:
        said = r.get("sprint")
        if isinstance(said, int) and not isinstance(said, bool) and said != named:
            sprint += named is not None
            named = said
        stage, kind = str(r.get("stage") or ""), r.get("kind")
        if kind == "model_request":
            opened.setdefault(stage, []).append((_at(r), sprint))
        elif kind == "model_error" and opened.get(stage):
            opened[stage].pop(0)
        elif kind == "model_response" and opened.get(stage):
            began, in_sprint = opened[stage].pop(0)
            ended = _at(r)
            if began is None or ended is None:
                continue
            output = int(((r.get("usage") or {}).get("output_tokens")) or 0)
            reasoning = min(output, int(r.get("reasoning_chars") or 0) // 4)
            out.append({"kind": kind_of(stage), "sprint": in_sprint, "start": began, "end": max(ended, began),
                        "reasoning_share": reasoning / output if output else 0.0})
    return sorted(out, key=lambda c: c["start"])


def _second_pass(calls: list[dict[str, Any]]) -> list[bool]:
    """Whether each call (in start order) is a second pass."""
    starts = [c["start"] for c in calls]
    last_of: dict[str, int] = {}
    visits: Counter = Counter()
    fixing_from: float | None = None
    second: list[bool] = []
    for i, call in enumerate(calls):
        kind, key = call["kind"], (call["kind"], call["sprint"])
        previous = last_of.get(kind)
        if previous is None or calls[previous]["sprint"] != call["sprint"]:
            visits[key] += 1
        else:
            since = calls[previous]["end"]
            j = bisect.bisect_left(starts, since)
            while j < len(calls) and calls[j]["start"] < call["start"]:
                if calls[j]["kind"] != kind and calls[j]["end"] <= call["start"]:
                    visits[key] += 1
                    break
                j += 1
        last_of[kind] = i
        if kind in ALWAYS_SECOND and fixing_from is None:
            fixing_from = call["start"]
        second.append(kind in ALWAYS_SECOND or visits[key] > 1
                      or (kind in SECOND_AFTER_FIXING and fixing_from is not None))
    return second


def _column(text: str) -> str:
    return _NOT_A_WORD.sub("_", text.lower()).strip("_") or "none"


def summary(records: Iterable[Any]) -> dict[str, float]:
    """The ledger's scalars: first-pass, second-pass and reasoning minutes, and the fixing visits' minutes by the
    source of the defect they were shown and by how it ended."""
    records = [r for r in records if isinstance(r, dict)]
    calls = _calls(records)
    second = _second_pass(calls)
    seconds = [c["end"] - c["start"] for c in calls]
    out: dict[str, float] = {
        "first_pass_minutes": round(sum(s for s, again in zip(seconds, second) if not again) / 60, 1),
        "second_pass_minutes": round(sum(s for s, again in zip(seconds, second) if again) / 60, 1),
        "reasoning_minutes_estimated": round(sum(s * c["reasoning_share"] for s, c in zip(seconds, calls)) / 60, 1),
    }
    by_source: Counter = Counter()
    by_outcome: Counter = Counter()
    for visit in fixing_visits(records):
        by_source[_column(visit["source"])] += visit["seconds"]
        by_outcome[OUTCOMES.get(visit["outcome"], "other")] += visit["seconds"]
    for name, total in sorted(by_source.items()):
        out[f"fix_minutes_source_{name}"] = round(total / 60, 1)
    for name, total in sorted(by_outcome.items()):
        out[f"fix_minutes_outcome_{name}"] = round(total / 60, 1)
    return out


__all__ = ["ALWAYS_SECOND", "OUTCOMES", "SECOND_AFTER_FIXING", "kind_of", "summary"]
