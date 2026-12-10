"""Each fixing stage's visits, keyed by sprint and attempt as well as by name, read from a run's transcript.

A fixing stage is named for its test round and its defect's place (`defect_fix_<round>_<index>`), and the round counts
from one again in each sprint and after each re-plan, so one name is several visits. Measured over a window of runs
(fixer review 2026-12-07): 72 of 371 fixing names held more than 17 calls, up to 76, and every per-stage count (calls,
writes, cap hits) mixed visits. `visits` gives one row per visit: its sprint, its attempt, its model calls, whether it
wrote a file and at which call it first did, the commands it ran, the rewrite's calls in it, the seconds its model
calls took, the source of the defect it was shown (`test round`, `mutation`, `acceptance suite`...) and how its defect
ended.

How a visit is told from the next one of the same name, from records the run already writes:

- the sprint is the last `sprint` a record carried (the defect ledger's records carry it);
- the attempt is the `attempt` a defect record carried (its sprint's re-plans), else it is counted: a test round
  starting at a round no higher than one this attempt already ran, after fixing or planning work, starts the next one;
- a test round's records, or a new sprint, end every open visit: a fixing name seen again after them is a new visit.
  Fixers side by side interleave their records and are one visit each.

`effects_lines` gives `loop.sh effects` the fixer's yield per call and per visit. Read-only: nothing in a run reads it.
Nothing here names a language, a framework or a runner.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
import statistics
from collections import Counter
from typing import Any, Iterable

#: The transcript record of the candidate rewrites asked after a failed fix (`nodes.fixes._fixed_by_rewriting`).
CANDIDATES_AFTER_A_FAILED_FIX = "candidates_after_a_failed_fix"
#: The transcript record of a fixer's write whose after-write check could not say (`verify_after_write`).
AFTER_WRITE_UNMEASURED = "after_write_unmeasured"

_FIXING = re.compile(r"^defect_fix")
_ROUND = re.compile(r"^test_round_(\d+)$")
_PLANNING = "technical_lead"
#: The tools that change a file (as `surrender_evidence.WRITING_TOOLS`, with the deepagents names).
WRITES = frozenset({"write_artifact", "edit_artifact", "replace_lines", "replace_approved_lines", "move_artifact",
                    "delete_artifact", "write_file", "edit_file"})
#: The tools that run a command in the sandbox.
COMMANDS = frozenset({"run_terminal_command", "run_validation"})
#: The ledger's events that end a defect's visit, the last one standing as the visit's outcome.
OUTCOMES = frozenset({"fixed", "left open", "unverified", "reverted", "closed", "closed without a fixer", "deferred",
                      "closed by the round's measurement"})
#: Harness records of a change written without a write tool: kind -> whether the record says one was written.
_HARNESS_WRITES = {
    CANDIDATES_AFTER_A_FAILED_FIX: lambda r: bool(r.get("kept")),
    "first_try_candidates": lambda r: bool(r.get("kept")),
    "candidate_fixes": lambda r: bool(r.get("kept")),
    "kept_fix_candidate": lambda r: r.get("action") == "replayed",
}
#: How a write that did not happen answers (as `verify_after_write`): an error, a refusal, nothing changed.
_NOT_WRITTEN = re.compile(
    r'^\s*(?:\[[^\]]*\]\s*)?(?:\{\s*"error"|Error\b|Refusing\b|Not running|\{[^{}]*"status":\s*"(?:unchanged|already_applied)")')


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _at(record: dict[str, Any]) -> float | None:
    try:
        return datetime.fromisoformat(str(record.get("at"))).timestamp()
    except (TypeError, ValueError):
        return None


def _did_not_write(raw: Any) -> bool:
    if isinstance(raw, dict):
        return bool(raw.get("error"))
    return bool(_NOT_WRITTEN.match(raw if isinstance(raw, str) else json.dumps(raw, default=str)))


def visits(records: Iterable[Any]) -> list[dict[str, Any]]:
    """One row per visit of a fixing stage, in the order the visits began."""
    sprint: int | None = None
    attempt = highest = last_round = 0
    worked = False
    open_: dict[str, dict[str, Any]] = {}
    seen: Counter = Counter()
    out: list[dict[str, Any]] = []
    writes: dict[Any, tuple[dict[str, Any], int]] = {}
    asked: dict[str, list[float | None]] = {}

    def wrote(visit: dict[str, Any], at_call: int) -> None:
        if not visit["wrote"]:
            visit["wrote"], visit["first_write_call"] = True, at_call

    for r in records:
        if not isinstance(r, dict):
            continue
        stage = str(r.get("stage") or "")
        kind = r.get("kind")
        round_ = _ROUND.match(stage)
        if round_:
            number = int(round_.group(1))
            if worked and number <= highest:
                attempt, highest = attempt + 1, 0
            highest, last_round, worked = max(highest, number), number, False
            open_.clear()
        elif stage == _PLANNING:
            worked = True
        said_sprint = _int(r.get("sprint"))
        if said_sprint is not None and said_sprint != sprint:
            sprint, attempt, highest = said_sprint, 0, last_round
            open_.clear()
        said_attempt = _int(r.get("attempt")) if kind == "defect" else None
        if said_attempt is not None:
            attempt = said_attempt
        if not _FIXING.match(stage):
            continue
        worked = True
        visit = open_.get(stage)
        if visit is None:
            seen[stage] += 1
            visit = {"stage": stage, "sprint": sprint, "attempt": attempt, "visit": seen[stage], "calls": 0,
                     "output_tokens": 0, "wrote": False, "first_write_call": None, "commands": 0,
                     "rewrite_calls": 0, "rewrite_unchanged": 0, "rewrite_wrote": False, "candidates_answered": False,
                     "unmeasured_checks": 0, "seconds": 0.0, "source": "", "outcome": ""}
            open_[stage] = visit
            out.append(visit)
        if kind == "model_request":
            asked.setdefault(stage, []).append(_at(r))
        elif kind == "model_error" and asked.get(stage):
            asked[stage].pop(0)
        elif kind == "model_response":
            visit["calls"] += 1
            began, ended = (asked[stage].pop(0) if asked.get(stage) else None), _at(r)
            if began is not None and ended is not None:
                visit["seconds"] = round(visit["seconds"] + max(ended - began, 0.0), 1)
            visit["output_tokens"] += int(((r.get("usage") or {}).get("output_tokens")) or 0)
        elif kind == "tool_call":
            tool = str(r.get("tool") or "")
            if tool in COMMANDS:
                visit["commands"] += 1
            elif tool in WRITES:
                writes[r.get("call_id")] = (visit, visit["calls"])
        elif kind == "tool_result" and r.get("call_id") in writes:
            asked, at_call = writes.pop(r.get("call_id"))
            if not _did_not_write(r.get("result") if r.get("result") is not None else r.get("content") or ""):
                wrote(asked, at_call)
        elif kind == "defect":
            event = str(r.get("event") or "")
            detail = str(r.get("detail") or "")
            visit["source"] = visit["source"] or str(r.get("source") or "")
            if event == "rewrite reply":
                visit["rewrite_calls"] += 1
                if detail.startswith("unchanged:"):
                    visit["rewrite_unchanged"] += 1
                elif detail.startswith("changed:"):
                    visit["rewrite_wrote"] = True
                    wrote(visit, visit["calls"])
            elif event in OUTCOMES:
                visit["outcome"] = event
        elif kind == AFTER_WRITE_UNMEASURED:
            visit["unmeasured_checks"] += 1
        elif kind in _HARNESS_WRITES and _HARNESS_WRITES[kind](r):
            wrote(visit, visit["calls"])
            visit["candidates_answered"] = visit["candidates_answered"] or kind == CANDIDATES_AFTER_A_FAILED_FIX
    return out


def summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    """The KPI row's scalars of `visits`: visits, and those that called the model and wrote nothing."""
    return {"fix_visit_count": len(rows),
            "fix_visits_without_a_write": sum(1 for v in rows if v["calls"] and not v["wrote"])}


def _rewrite_line(rows: list[dict[str, Any]]) -> str:
    label = "LF.2090 rewrite calls (fix_by_rewriting), and the defects they fixed"
    calls = sum(v["rewrite_calls"] for v in rows)
    if not calls:
        return f"     -  {label}: not reached"
    fixed = sum(1 for v in rows if v["rewrite_wrote"] and v["outcome"] == "fixed")
    unchanged = sum(v["rewrite_unchanged"] for v in rows)
    visited = sum(1 for v in rows if v["rewrite_calls"])
    return (f"  {calls:>4}  {label}: {fixed} defect(s) fixed in {visited} visit(s), {fixed / calls:.2f} a call; "
            f"{unchanged} sent the file back unchanged")


def _candidates_line(records: list[dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    label = "LF.2090 attempts after a failed fix given candidate rewrites"
    asked = [r for r in records if r.get("kind") == CANDIDATES_AFTER_A_FAILED_FIX]
    if not asked:
        return f"     -  {label}: not reached"
    calls = sum(int(r.get("calls") or 0) for r in asked)
    answered = [r for r in asked if r.get("kept")]
    stuck = sum(1 for r in asked if r.get("stuck"))
    fixed = sum(1 for v in rows if v["candidates_answered"] and v["outcome"] == "fixed")
    return (f"  {len(asked):>4}  {label} ({calls} calls; {len(answered)} answered by one, {fixed} of those visits "
            f"fixed; {stuck} stuck)")


def _no_write_line(rows: list[dict[str, Any]]) -> str:
    label = "LF.2090 fixing visits wrote no file"
    called = [v for v in rows if v["calls"]]
    if not called:
        return f"     -  {label}: not reached"
    idle = [v for v in called if not v["wrote"]]
    if not idle:
        return f"     0  {label} (of {len(called)} visits)"
    ends = Counter(v["outcome"] or "no outcome" for v in idle)
    firsts = [v["first_write_call"] for v in called if v["first_write_call"]]
    return (f"  {len(idle):>4}  {label} (of {len(called)} visits; {sum(v['calls'] for v in idle)} calls, median "
            f"{statistics.median(v['calls'] for v in idle):g} a visit; "
            + ", ".join(f"{end} {n}" for end, n in ends.most_common())
            + (f"; a writing visit's first write at median call {statistics.median(firsts):g}" if firsts else "")
            + ")")


def _unmeasured_line(records: list[dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    label = "LF.2090 fixing visits whose after-write check could not say"
    checks = [r for r in records if r.get("kind") == AFTER_WRITE_UNMEASURED]
    raised = sum(1 for r in records if r.get("kind") == "degraded" and r.get("mechanism") == "verify_after_write")
    if not checks and not raised:
        return f"     -  {label}: not reached"
    silent = sum(1 for r in checks if not r.get("told"))
    return (f"  {sum(1 for v in rows if v['unmeasured_checks']):>4}  {label} ({len(checks)} write(s), {silent} with "
            f"nothing told the fixer; {raised} check(s) raised)")


def effects_lines(records: Iterable[Any]) -> list[str]:
    """`loop.sh effects`: the rewrite's yield per call, the candidates after a failed fix, the fixing visits that
    wrote nothing, and the visits whose after-write check could not say."""
    records = [r for r in records if isinstance(r, dict)]
    rows = visits(records)
    return [_rewrite_line(rows), _candidates_line(records, rows), _no_write_line(rows),
            _unmeasured_line(records, rows)]


__all__ = ["AFTER_WRITE_UNMEASURED", "CANDIDATES_AFTER_A_FAILED_FIX", "COMMANDS", "OUTCOMES", "WRITES",
           "effects_lines", "summary", "visits"]
