"""What each accepted sprint's product passed, kept when the sprint is accepted (LF.2399, LF.2401).

Two stop rules of a run of more than one sprint read a later measurement as if it were the accepted sprint's. Measured
on a medium run: the escalation's "more than half deferred" rule counted 14 of 25 criteria as lost, four of them
accepted a sprint earlier at 24 of 24 - a later sprint's page tests carried their tags too - and stopped a product that
passed every hidden test. And a stop after an accepted sprint delivered that sprint's commit while the run's best
attempt passed every test that commit passed and many more (54 of 65, 89 of 92), so the person got less than was
proven.

At each sprint's acceptance (`nodes.closing.sprint_advance_node`) the names of the acceptance tests its product passed
are kept, with the sprint's commit. The half rule then counts a criterion accepted in an earlier sprint only when one
of the tests that sprint passed fails now (`still_held_from_an_earlier_sprint`), and a stop delivers the best attempt
when it passes every one of them (`app.graph.partial_delivery`). Without a record (a run accepted before it was kept),
both read as they did.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.observability.degraded import degraded

FILE = ".harness/accepted-sprints.json"


def passed_tests(saved: dict[str, Any]) -> list[str]:
    """The names of the acceptance tests a saved measurement (`suite.last_result`) shows passing, each once."""
    entries = {**(saved.get("criteria") or {}), **(saved.get("change_requests") or {})}
    names = [str(test.get("name") or "") for entry in entries.values() if isinstance(entry, dict)
             for test in entry.get("tests") or [] if isinstance(test, dict) and test.get("outcome") == "passed"]
    return sorted({name for name in names if name})


def passed_criteria(saved: dict[str, Any]) -> list[str]:
    """The criteria a saved measurement shows passing."""
    return [str(cid) for cid, entry in (saved.get("criteria") or {}).items()
            if isinstance(entry, dict) and entry.get("status") == "passed"]


def _read(root: Path) -> dict[str, Any]:
    try:
        found = json.loads((root / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def record(repo_root: str | Path, sprint: int) -> None:
    """Keep what sprint `sprint` (1-based) passed as it is accepted, from the suite's last measurement. Never raises."""
    try:
        from app.acceptance import suite
        from app.tools.version_control import sprint_commit

        root = Path(repo_root)
        saved = suite.last_result(root) or {}
        if not saved.get("ran"):
            return
        kept = _read(root)
        kept[str(int(sprint))] = {"passed": passed_tests(saved), "commit": sprint_commit(root, int(sprint))}
        (root / FILE).parent.mkdir(parents=True, exist_ok=True)
        (root / FILE).write_text(json.dumps(kept, indent=2) + "\n", encoding="utf-8")
    except Exception as error:  # noqa: BLE001 - a record is evidence; the sprint goes on without it
        degraded("accepted_sprints.record", error)


def passed_at(repo_root: str | Path, sprint: int) -> set[str] | None:
    """The acceptance tests sprint `sprint` (1-based) passed when it was accepted; None when nothing was kept."""
    entry = _read(Path(repo_root)).get(str(int(sprint)))
    if not isinstance(entry, dict) or not isinstance(entry.get("passed"), list):
        return None
    return {str(name) for name in entry["passed"]}


def _accepted(state: Any) -> set[int]:
    return {int(entry.get("sprint_index") or 0) for entry in state.get("sprint_attempts") or []
            if isinstance(entry, dict) and entry.get("status") == "Completed"}


def still_held_from_an_earlier_sprint(state: Any, failing: list[dict[str, Any]]) -> list[str]:
    """Of the failing criteria `failing` (the suite's entries), those an earlier sprint accepted whose failing tests
    are none of the tests that sprint passed: what was proven then still holds, and the failure is a later test's.
    [] without a record. Never raises."""
    try:
        root = state["repository"].root_path
        index = int(state.get("current_sprint_index") or 0)
        sprints = list(getattr(state.get("sprint_plan"), "sprints", None) or [])
        accepted = _accepted(state)
        held: list[str] = []
        for entry in failing:
            cid = str(entry.get("id") or "")
            earlier = next((i for i in range(min(index, len(sprints)))
                            if i in accepted and cid in (getattr(sprints[i], "criteria", None) or [])), None)
            if earlier is None:
                continue
            own = passed_at(root, earlier + 1)
            failed = [str(t.get("name") or "") for t in entry.get("tests") or []
                      if isinstance(t, dict) and t.get("outcome") == "failed"]
            if own is not None and failed and not any(name in own for name in failed):
                held.append(cid)
        return held
    except Exception as error:  # noqa: BLE001 - every failing criterion counts, as before
        degraded("accepted_sprints.still_held", error)
        return []


__all__ = ["FILE", "passed_at", "passed_criteria", "passed_tests", "record", "still_held_from_an_earlier_sprint"]
