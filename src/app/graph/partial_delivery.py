"""What a run that stops after accepted sprints still delivers (launch plan L3, quality review change 5).

Found in the launch reviews of 2026-12-02: a medium run ended "failed" with two sprints accepted and 9 of 13 criteria
passing, another with 4 of 17 proven, and in both the person received nothing - the last accepted sprint's commit and
the best attempt existed, but nothing offered them or said what they proved.

When a run fails after at least one accepted sprint (its budget, an escalation's limit, a stage with no answer), the
failed end (`nodes.closing.failed_node`) records this: the sprints accepted, the commit the last of them was tagged at
(`sprint-<n>`, written when its milestone review accepted it; "" for a sprint an escalation accepted, which is not
tagged), the criteria those sprints proved and those not proven. The run's terminal marker carries it
(`terminal_state.mark`), the product download is built from that commit when there is one
(`product_archive.what_it_holds`), and the handover page opens with the PARTIAL notice and both lists
(`handover_document`). The workspace itself is left as the run left it, so a person can still resume the run.

Proven: the criteria the accepted sprints' plan gave them, less those they shipped deferred or cut; where the plan
names no criteria per sprint, those the last measurement passed. Not proven: every other criterion.

The best attempt instead of the accepted commit (LF.2401): when the run's best attempt of the sprint it stopped in
(`best_attempt`) passed every acceptance test the last accepted sprint's product passed (`accepted_sprints`) and more,
the delivery is that attempt's commit, and the criteria it passed are proven too. Measured on four medium runs: each
delivered sprint 1's commit (12 to 16 criteria) while the best attempt, kept on record, stood at 54 of 65, 49 of 52,
38 of 45 and 89 of 92 with every hidden test passing. One accepted test it no longer passes, and the accepted commit
is delivered as before.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.observability.degraded import degraded

#: The marker's words, at the head of the handover page and in the run's error.
PARTIAL = "PARTIAL DELIVERY"


def _order(cid: str) -> tuple[str, int]:
    return re.sub(r"\d+", "", cid), int(re.sub(r"\D", "", cid) or 0)


def _accepted(state: Any) -> list[int]:
    """The indexes of the sprints with a completed (accepted) attempt, in order."""
    return sorted({int(entry.get("sprint_index") or 0) for entry in state.get("sprint_attempts") or []
                   if isinstance(entry, dict) and entry.get("status") == "Completed"})


def _cut_by(state: Any, accepted: list[int]) -> set[str]:
    """The criteria the accepted sprints went on without: deferred, or a scope cut."""
    cut: set[str] = set()
    for entry in state.get("sprint_attempts") or []:
        if not isinstance(entry, dict) or entry.get("status") != "Completed":
            continue
        if int(entry.get("sprint_index") or 0) not in accepted:
            continue
        cut |= {str(cid) for cid in entry.get("deferred") or []}
        cut |= {str(c.get("id")) for c in entry.get("scope_cuts") or [] if isinstance(c, dict) and c.get("id")}
    return cut


def _every_criterion(state: Any, root: Any) -> list[str]:
    try:
        from app.acceptance import suite

        found = [c.id for c in suite.criteria(root)]
        if found:
            return found
    except Exception as error:  # noqa: BLE001 - the brief's numbering instead
        degraded("partial_delivery.criteria", error)
    from app.acceptance.criteria import number

    return [c.id for c in number(getattr(state.get("document"), "text", "") or "", state.get("product_intake"))]


def _passed_last(root: Any) -> list[str]:
    try:
        from app.acceptance import suite

        measured = (suite.last_result(root) or {}).get("criteria") or {}
    except Exception as error:  # noqa: BLE001
        degraded("partial_delivery.measured", error)
        return []
    return [cid for cid, entry in measured.items() if isinstance(entry, dict) and entry.get("status") == "passed"]


def _the_best_attempt_holding(root: Any, sprint: int) -> dict[str, Any]:
    """The best attempt's record when it passed every acceptance test sprint `sprint` (1-based) passed as it was
    accepted, and more; {} otherwise, or when either was not kept."""
    from app.graph import accepted_sprints, best_attempt

    best = best_attempt._best(Path(root))  # noqa: SLF001 - the record, as `better_than_now` reads it
    passing = {str(name) for name in best.get("passing") or []}
    accepted = accepted_sprints.passed_at(root, sprint)
    if not best.get("commit") or not passing or accepted is None:
        return {}
    if not accepted <= passing or len(passing) <= len(accepted):
        return {}
    return best


def of_the_run(state: Any) -> dict[str, Any] | None:
    """What the accepted sprints deliver of a failed run, or None when no sprint was accepted. Never raises."""
    try:
        accepted = _accepted(state)
        if not accepted or state.get("repository") is None:
            return None
        root = state["repository"].root_path
        sprints = list(getattr(state.get("sprint_plan"), "sprints", None) or [])
        named = [str(cid) for index in accepted if index < len(sprints)
                 for cid in (getattr(sprints[index], "criteria", None) or [])]
        cut = _cut_by(state, accepted)
        if named:
            proven, basis = [cid for cid in dict.fromkeys(named) if cid not in cut], "the accepted sprints' criteria"
        else:
            proven, basis = [cid for cid in _passed_last(root) if cid not in cut], "the last measurement"
        every = list(dict.fromkeys([*_every_criterion(state, root), *proven]))
        proven = sorted(set(proven), key=_order)
        not_proven = sorted((cid for cid in every if cid not in set(proven)), key=_order)
        last = accepted[-1] + 1
        from app.tools.version_control import sprint_commit

        commit = sprint_commit(root, last)
        best = _the_best_attempt_holding(root, last)
        if best:
            proven = sorted({*proven, *(str(cid) for cid in best.get("criteria") or [])}, key=_order)
            not_proven = sorted((cid for cid in every if cid not in set(proven)), key=_order)
            basis += " and the criteria the best attempt passed"
        return {
            "accepted_sprints": [index + 1 for index in accepted],
            "sprints_planned": len(sprints),
            "tag": f"sprint-{last}" if commit and not best else "",
            "commit": str(best["commit"]) if best else commit,
            "proven": proven,
            "not_proven": not_proven,
            "basis": basis,
            **({"version": "best", "accepted_commit": commit,
                "best": {"passed": int(best.get("passed") or 0), "tests": int(best.get("tests") or 0)}}
               if best else {}),
        }
    except Exception as error:  # noqa: BLE001 - a failed run ends as before without it
        degraded("partial_delivery", error)
        return None


def said(partial: dict[str, Any] | None) -> str:
    """The partial delivery in one paragraph, for the run's error and its final report; "" for none."""
    if not partial:
        return ""
    proven, not_proven = list(partial.get("proven") or []), list(partial.get("not_proven") or [])
    sprints = ", ".join(str(n) for n in partial.get("accepted_sprints") or [])
    where = (f"the product as sprint {partial['accepted_sprints'][-1]} was accepted (commit {partial['commit']})"
             if partial.get("commit") else "the product as the run left it")
    if partial.get("version") == "best":
        best = partial.get("best") or {}
        where = (f"the run's best attempt (commit {partial['commit']}, {best.get('passed', 0)} of "
                 f"{best.get('tests', 0)} acceptance tests passing), which passes every acceptance test sprint "
                 f"{partial['accepted_sprints'][-1]}'s accepted product passed")
    by = f"the accepted sprint(s) {sprints}" + (" and the best attempt" if partial.get("version") == "best" else "")
    return (f"{PARTIAL}: {len(proven)} of {len(proven) + len(not_proven)} criteria proven by {by}"
            + (f" ({', '.join(proven)})" if proven else "")
            + (f"; not proven: {', '.join(not_proven)}" if not_proven else "")
            + f". The download holds {where}.")


__all__ = ["PARTIAL", "of_the_run", "said"]
