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
- a call's reasoning is its reasoning characters at four a token, as a share of its output tokens, of its seconds;
- a fixing call's minutes go to the defect it was shown and how that defect ended (`fixing_calls`).

An estimate: two runs on one server stretch each other's calls. Read-only: nothing in a run reads it. Nothing here
names a language, a framework or a runner.
"""
from __future__ import annotations

import bisect
import re
from collections import Counter
from datetime import datetime
from typing import Any, Iterable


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


_FIXING = re.compile(r"^defect_fix")
_ROUND = re.compile(r"^test_round_\d+$")
#: A defect's events that say how it ended, the first after a call standing as that call's outcome.
_ENDINGS = frozenset(OUTCOMES) - {""} | {"closed without a fixer", "deferred", "closed by the round's measurement"}


def fixing_calls(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each answered model call of a fixing stage: its seconds, its defect's source and how that defect ended.

    A call is put to the defect the first record after its reply names (`rewrite reply`), else the one the stage last
    showed before its request (`defect` records carry `defect_id`), and takes that
    defect's first ending written after the call, under whichever stage wrote it: the rewrite path answers a whole
    batch under one stage name and the outcome is written under the defect's own. A call no record names a defect for
    takes its stage's own records: the source of the last defect record before it (else the next), and the next
    ending on its stage before a test round or a new sprint.
    """
    shown: dict[str, tuple[str, str]] = {}
    answered: dict[str, dict[str, Any]] = {}
    asked: dict[str, list[tuple[float | None, tuple[str, str] | None]]] = {}
    calls: list[dict[str, Any]] = []
    for index, r in enumerate(records):
        stage = str(r.get("stage") or "")
        if not _FIXING.match(stage):
            continue
        kind = r.get("kind")
        if kind == "defect" and r.get("defect_id"):
            named = (str(r["defect_id"]), str(r.get("source") or ""))
            if r.get("event") == "shown":
                shown[stage] = named
            elif stage in answered:
                # What the reply was about (`rewrite reply`): fixers side by side share a stage name, so a reply
                # answers the request asked before it in order only approximately; the record after it says.
                answered.pop(stage)["defect"] = named
        elif kind == "model_request":
            asked.setdefault(stage, []).append((_at(r), shown.get(stage)))
        elif kind == "model_error" and asked.get(stage):
            asked[stage].pop(0)
        elif kind == "model_response" and asked.get(stage):
            began, defect = asked[stage].pop(0)
            ended = _at(r)
            if began is not None and ended is not None:
                calls.append({"index": index, "stage": stage, "seconds": max(ended - began, 0.0), "defect": defect})
                answered[stage] = calls[-1]
    endings: dict[str, list[tuple[int, str]]] = {}
    for index, r in enumerate(records):
        if r.get("kind") == "defect" and r.get("defect_id") and r.get("event") in _ENDINGS:
            endings.setdefault(str(r["defect_id"]), []).append((index, str(r["event"])))
    for call in calls:
        call["source"], call["outcome"] = _attributed(records, call, endings)
    return calls


def _attributed(records: list[dict[str, Any]], call: dict[str, Any],
                endings: dict[str, list[tuple[int, str]]]) -> tuple[str, str]:
    """(source, outcome) of one fixing call, as `fixing_calls` says; `endings` is each defect's endings by position."""
    defect = call["defect"]
    if defect is not None:
        defect_id, source = defect
        found = endings.get(defect_id) or []
        at = bisect.bisect_right([index for index, _ in found], call["index"])
        return source, (found[at][1] if at < len(found) else "")
    stage = call["stage"]
    source = next((str(r.get("source") or "") for r in reversed(records[: call["index"]])
                   if r.get("kind") == "defect" and r.get("stage") == stage and r.get("source")), "")
    outcome = ""
    for r in records[call["index"] + 1:]:
        if _ROUND.match(str(r.get("stage") or "")):
            break
        if r.get("kind") == "defect" and r.get("stage") == stage:
            source = source or str(r.get("source") or "")
            if r.get("event") in _ENDINGS:
                outcome = str(r.get("event"))
                break
    return source, outcome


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
    for call in fixing_calls(records):
        by_source[_column(call["source"])] += call["seconds"]
        by_outcome[OUTCOMES.get(call["outcome"], "other")] += call["seconds"]
    for name, total in sorted(by_source.items()):
        out[f"fix_minutes_source_{name}"] = round(total / 60, 1)
    for name, total in sorted(by_outcome.items()):
        out[f"fix_minutes_outcome_{name}"] = round(total / 60, 1)
    return out


__all__ = ["ALWAYS_SECOND", "OUTCOMES", "SECOND_AFTER_FIXING", "fixing_calls", "kind_of", "summary"]
