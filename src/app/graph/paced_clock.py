"""The paced clock: a run's active minutes without the time it waited on the model, and a slower model's allowance.

Found in the frozen week of 2026-12-24: with ten runs sharing one model server, 28-35% of every run (46-108 minutes)
was its model calls waiting - queued behind other runs, or on a busy server - and two runs whose products passed every
hidden test were stopped as past their whole-run budget. The budgets (`run_fit`, `sprint_time_budget`) counted wall
minutes, so they measured the server's load as much as the run's work. Owner, 12-24: waiting on the model is not build
time, and a slower model takes longer.

So each model call's time is split into work and wait. Work is what the call takes at the model's own pace: its output
tokens times the output pace, plus its uncached input tokens times the input pace, never more than the call took. Wait
is the rest. Where calls overlap, each stretch of overlapping calls waited for its calls' share of wait
(`1 - work / took`, summed over them), so two calls queued side by side are not taken off twice. The waits come off the
clock only inside the minutes it already counts.

The paces are measured from the run's own calls to each model (the name its answers carry), never configured or read
for any engine: only the timings and the OpenAI-style `usage` counts the transcript records. The output pace is the
fastest tenth (`FASTEST_SHARE`) of seconds per output token over the calls with more than `LONG_OUTPUT` output tokens;
the input pace the fastest tenth of what is left of a call's time per uncached input token, over the calls with more
than `LONG_INPUT`. Measured on seven of the week's transcripts the fastest tenth is stable (12.9-14.3 ms an output
token) while the median is two to three times it. Until a model has `LEAST_CALLS` such calls, or for a call whose answer
carries no counts, the call counts in full, as before.

A slower model gets more minutes: the budgets stay in reference minutes, and the run's model (the one that wrote most of
its output) at `pace_factor` times `REFERENCE_OUTPUT_PACE` gets that many times them, clamped to `[1, MOST_FACTOR]` - a
fast model's budget is never shrunk here.

A run's own fastest tenth is the model's pace only if the run ever met an idle server. Measured over the frozen week
that ended 2026-12-30 (317 runs): the "own pace" of one model on one server ran from 3.9 to 16.6 ms an output token
(median 5.7 on a quiet day, 14.9 on a loaded one), the clock took off 293 of about 620 hours of load, and paced minutes
doubled between two days for the same work. So a pace can be given from outside the run (`known`, from
`app.graph.pace_profile`): an operator-declared pace, which wins, or the rolling profile of the model's pace across
recent runs, which counts only where it is faster than the run's own - a pace slower than the profile is load, never a
slower model. A given pace also applies from a run's first call, before it has `LEAST_CALLS` of its own. Pure functions
over parsed records.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Sequence

#: Seconds an output token takes at the reference pace: the fastest tenth of the calls to the model served when the
#: budgets were measured (12.9-14.3 ms over seven transcripts of the week of 2026-12-24). A model this pace or faster
#: gets the budgets as they are.
REFERENCE_OUTPUT_PACE = 0.0135
#: The most times its budget a slower model gets: past four times the reference pace the pace is more likely a server
#: that never answered fast than a model that slow.
MOST_FACTOR = 4.0
#: The share of the fastest calls whose pace is the model's own: the tenth, so a call that waited is not the measure.
FASTEST_SHARE = 0.1
#: A call writing more than this many output tokens measures the output pace (a short answer's time is mostly reading).
LONG_OUTPUT = 300
#: A call reading more than this many uncached input tokens measures the input pace.
LONG_INPUT = 5000
#: Fewer measuring calls than this to a model, and its calls count in full: a tenth of twenty is two calls.
LEAST_CALLS = 20

#: The usage block of a `model_response` line, one level of nesting deep; text inside the record's other fields is
#: escaped, so its quotes carry a backslash and never match.
_USAGE = re.compile(r'"usage":\s*(\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})')
_ANSWERED_BY = re.compile(r'"answered_by":\s*"((?:[^"\\]|\\.)*)"')


@dataclass(frozen=True)
class Call:
    """One answered model call: when it was sent and answered, which model answered, and its token counts (None when
    the answer carried none)."""

    start: datetime
    end: datetime
    model: str = ""
    output_tokens: int | None = None
    uncached_input: int | None = None

    @property
    def took(self) -> float:
        return max((self.end - self.start).total_seconds(), 0.0)

    @property
    def counted(self) -> bool:
        return self.output_tokens is not None and self.uncached_input is not None


#: Where a pace came from: the run's own calls, the rolling profile across runs, or the operator's declaration.
OWN, PROFILE, DECLARED = "own", "profile", "declared"


@dataclass(frozen=True)
class Pace:
    """A model's own pace: seconds an output token and an uncached input token take, the run's measuring calls it was
    read from, and where it came from (`OWN`, `PROFILE` or `DECLARED`)."""

    output: float
    input: float
    calls: int
    source: str = OWN


@dataclass(frozen=True)
class Clock:
    """What a stretch of a run counts: its active minutes, the minutes of them it waited on the model, the paced minutes
    left, the output pace of its model (None when not measured) and how many times the reference that is (at least 1).
    """

    active: float
    waited: float = 0.0
    pace: float | None = None
    factor: float = 1.0
    #: Minutes the stretch's model calls take at the paces used (`work_of`, summed per call): the model's work,
    #: comparable across days; None when no pace was known.
    at_pace: float | None = None
    #: Where the run's model's pace came from (`OWN`, `PROFILE`, `DECLARED`); "" when none was known.
    source: str = ""

    @property
    def paced(self) -> float:
        return max(self.active - self.waited, 0.0)

    def said(self) -> str:
        """The clock in words, for a stop's reason: empty when it counts as a wall clock would."""
        if self.pace is None and not self.waited:
            return ""
        pace = (f"; the model's pace {self.pace * 1000:.1f} ms an output token, {self.factor:.1f} times the reference"
                if self.pace is not None else "")
        return f"{self.active:.0f} on the wall clock, {self.waited:.0f} of them waiting on the model{pace}"

    def as_record(self) -> dict:
        return {"active_minutes": round(self.active, 1), "waited_minutes": round(self.waited, 1),
                "paced_minutes": round(self.paced, 1), "output_pace": None if self.pace is None else round(self.pace, 5),
                "pace_factor": round(self.factor, 2),
                "reference_pace_minutes": None if self.at_pace is None else round(self.at_pace, 1),
                "pace_source": self.source}


def usage_of(line: str) -> tuple[str, int | None, int | None]:
    """The model that answered, its output tokens and its uncached input tokens, read from a `model_response` line;
    None for counts it does not carry."""
    found = None
    for found in _USAGE.finditer(line):
        pass
    model = _ANSWERED_BY.findall(line)
    name = model[-1] if model else ""
    if found is None:
        return name, None, None
    try:
        usage = json.loads(found.group(1))
        out = int(usage["output_tokens"])
        given = int(usage["input_tokens"])
        cached = int(((usage.get("input_token_details") or {}).get("cache_read")) or 0)
    except (ValueError, KeyError, TypeError):
        return name, None, None
    return name, out, max(given - cached, 0)


def calls_from(records: Iterable[tuple[datetime, str, str, str]]) -> list[Call]:
    """The answered calls in a transcript's records (time, stage, kind, line), in the order they were sent.

    A response is paired with its stage's latest request not yet answered: a stage's own calls follow one another, so a
    request left without an answer (its worker stopped) is never paired with a later call's answer. Where one stage's
    calls do overlap, the pairing swaps only which overlapping call took how long, and their stretch counts the same. A
    failed call is not answered; a resume leaves every request before it unanswered.
    """
    waiting: dict[str, list[datetime]] = defaultdict(list)
    calls: list[Call] = []
    for moment, stage, kind, line in records:
        if kind == "model_request":
            waiting[stage].append(moment)
        elif kind == "model_error":
            if waiting[stage]:
                waiting[stage].pop()
        elif kind == "resumed":
            waiting.clear()
        elif kind == "model_response" and waiting[stage]:
            model, out, uncached = usage_of(line)
            calls.append(Call(waiting[stage].pop(), moment, model, out, uncached))
    return sorted(calls, key=lambda call: call.start)


def _fastest(values: Sequence[float]) -> float:
    ordered = sorted(values)
    return ordered[max(math.ceil(FASTEST_SHARE * len(ordered)) - 1, 0)]


def paces(calls: Iterable[Call], known: dict[str, Pace] | None = None) -> dict[str, Pace]:
    """Each model's pace, from its calls and the paces `known` from outside the run.

    A declared pace is the model's output pace whatever the run's calls say; a profile's counts where it is faster
    than the run's own fastest tenth, or where the run has fewer than `LEAST_CALLS` measuring calls. The input pace
    is read from the run's calls at that output pace, and a known input pace counts where it is faster. A model with
    neither a known pace nor `LEAST_CALLS` measuring calls has none.
    """
    known = known or {}
    by_model: dict[str, list[Call]] = defaultdict(list)
    for call in calls:
        if call.counted and call.took > 0:
            by_model[call.model].append(call)
    found: dict[str, Pace] = {}
    for model, own in by_model.items():
        long = [call for call in own if call.output_tokens > LONG_OUTPUT]
        given = known.get(model)
        mine = _fastest([call.took / call.output_tokens for call in long]) if len(long) >= LEAST_CALLS else None
        if given is not None and (given.source == DECLARED or mine is None or given.output < mine):
            output, source = given.output, given.source
        elif mine is not None:
            output, source = mine, OWN
        else:
            continue
        reading = [max(call.took - call.output_tokens * output, 0.0) / call.uncached_input
                   for call in own if call.uncached_input > LONG_INPUT]
        inputs = [pace for pace in ((_fastest(reading) if len(reading) >= LEAST_CALLS else 0.0),
                                    (given.input if given is not None else 0.0)) if pace > 0]
        found[model] = Pace(output, min(inputs) if inputs else 0.0, len(long), source)
    return found


def work_of(call: Call, pace: Pace | None) -> float:
    """The seconds of a call that were the model working: all of it without a pace or counts."""
    if pace is None or not call.counted:
        return call.took
    return min(call.output_tokens * pace.output + call.uncached_input * pace.input, call.took)


def wait_stretches(calls: Sequence[Call], found: dict[str, Pace]) -> list[tuple[datetime, datetime, float]]:
    """The stretches where calls were in flight, merged where they overlap, each with the share of it that waited."""
    stretches: list[tuple[datetime, datetime, float, float]] = []
    for call in sorted(calls, key=lambda c: c.start):
        work = work_of(call, found.get(call.model))
        if stretches and call.start < stretches[-1][1]:
            start, end, took, worked = stretches[-1]
            stretches[-1] = (start, max(end, call.end), took + call.took, worked + work)
        else:
            stretches.append((call.start, call.end, call.took, work))
    return [(start, end, (1 - worked / took) if took > 0 else 0.0) for start, end, took, worked in stretches]


def waited_seconds(stretches: Sequence[tuple[datetime, datetime, float]],
                   counted: Sequence[tuple[datetime, datetime]]) -> float:
    """The seconds waited on the model inside the spans the clock counts. Both lists sorted, each without overlaps."""
    total, i, j = 0.0, 0, 0
    while i < len(stretches) and j < len(counted):
        start, end, share = stretches[i]
        a, b = counted[j]
        overlap = (min(end, b) - max(start, a)).total_seconds()
        if overlap > 0:
            total += overlap * share
        if end <= b:
            i += 1
        else:
            j += 1
    return total


def the_run_s_model(calls: Iterable[Call]) -> str:
    """The model that wrote most of the run's output."""
    written: dict[str, int] = defaultdict(int)
    for call in calls:
        if call.counted:
            written[call.model] += call.output_tokens
    return max(written, key=written.get) if written else ""


def pace_factor(pace: Pace | None) -> float:
    """How many times its reference minutes a model of this pace gets: 1 with no pace, at most `MOST_FACTOR`."""
    if pace is None:
        return 1.0
    return min(max(pace.output / REFERENCE_OUTPUT_PACE, 1.0), MOST_FACTOR)


def at_pace_minutes(calls: Sequence[Call], found: dict[str, Pace], since: datetime | None = None) -> float:
    """Minutes the calls sent from `since` on take at their models' paces (`work_of`), each call counted alone."""
    return sum(work_of(call, found.get(call.model)) for call in calls if since is None or call.start >= since) / 60


def clock_of(calls: Sequence[Call], counted: Sequence[tuple[datetime, datetime]], active: float,
             known: dict[str, Pace] | None = None) -> Clock:
    """The paced clock over `counted` (the spans the clock counts, `active` minutes in all), from the run's calls and
    the paces `known` from outside it (`paces`)."""
    found = paces(calls, known)
    pace = found.get(the_run_s_model(calls))
    if not found:
        return Clock(active)
    waited = waited_seconds(wait_stretches(calls, found), counted) / 60
    since = counted[0][0] if counted else None
    return Clock(active, min(waited, active), pace.output if pace else None, pace_factor(pace),
                 at_pace_minutes(calls, found, since), pace.source if pace else "")


__all__ = ["Call", "Clock", "DECLARED", "FASTEST_SHARE", "LEAST_CALLS", "LONG_INPUT", "LONG_OUTPUT", "MOST_FACTOR",
           "OWN", "PROFILE", "Pace", "REFERENCE_OUTPUT_PACE", "at_pace_minutes", "calls_from", "clock_of",
           "pace_factor", "paces", "the_run_s_model", "usage_of", "wait_stretches", "waited_seconds", "work_of"]
