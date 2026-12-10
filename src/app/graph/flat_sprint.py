"""A sprint whose measurements stop moving ends its fix loop (behind `FLAT_MEASUREMENTS_END_THE_SPRINT`).

Measured on one medium run: a sprint's fix loop ran 44 fix stages and fixed 2; over its last 36 measurements the
product changed 25 times and never passed more than 36 of its 73 acceptance tests, while the attempt rules
(`stalled_sprint`, which counts flat re-plans, and `unchanged_fix_round`, which needs an unchanged product) never
fired - every fix changed the product, and none of them changed the count. Time budgets end a sprint, but nothing ended
a flat one early.

So the rule reads the measurements, not the attempts: the acceptance history (`app.acceptance.suite.HISTORY_FILE`)
records every measurement with its product's fingerprint and its pass count. Over the measurements of the suite as it
now stands (the latest test count; a suite that grew or was repaired starts a new count), it counts the distinct product
states measured since the best count was first reached. When `AFTER_FLAT_STATES` of them in a row beat nothing, the
fix loop ends and the sprint goes where a stalled sprint goes: the best attempt back, then the escalation, which
accepts it with the failing criteria named or stops it - not another fix round, and not another plan.

Off until measured: it could end a loop that would have converged. Measure it on replays of past runs' histories: the
minutes saved, and the gains a later state made that the rule would have cut off.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: How many distinct product states in a row may measure no better than the best before the fix loop ends.
AFTER_FLAT_STATES = 10

#: The words its decision gives, which the audit's switch-firing check reads.
SAID = "the sprint's measurements stopped moving"

#: The transcript record written when it ends a fix loop.
RECORD_KIND = "flat_sprint"


def enabled() -> bool:
    return is_on("FLAT_MEASUREMENTS_END_THE_SPRINT", ON_BY_DEFAULT)


def states_without_gain(entries: Iterable[dict[str, Any]]) -> tuple[int, int, int]:
    """(distinct product states measured since the best count was first reached, that best count, the suite's size).

    `entries` are acceptance-history lines, oldest first. Only measurements that ran count, and only those of the
    suite's latest size: the count of an earlier, smaller suite says nothing about this one. The product that first
    reached the best is not counted again when it is measured again (a best attempt put back is that product).
    """
    ran = [entry for entry in entries if isinstance(entry, dict) and entry.get("ran") and entry.get("product")]
    if not ran:
        return 0, 0, 0
    size = int(ran[-1].get("tests") or 0)
    segment: list[dict[str, Any]] = []
    for entry in reversed(ran):
        if int(entry.get("tests") or 0) != size:
            break
        segment.append(entry)
    segment.reverse()
    best, best_product, since = -1, "", set()
    for entry in segment:
        passed = int(entry.get("passed") or 0)
        if passed > best:
            best, best_product, since = passed, str(entry["product"]), set()
        elif str(entry["product"]) != best_product:
            since.add(str(entry["product"]))
    return len(since), max(best, 0), size


def _history(root: str | Path) -> list[dict[str, Any]]:
    from app.acceptance.suite import HISTORY_FILE

    path = Path(root) / HISTORY_FILE
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            found.append(entry)
    return found


def flat(root: str | Path) -> bool:
    """Whether the switch is on and the last `AFTER_FLAT_STATES` product states each failed to beat the best.
    Never raises."""
    if not enabled():
        return False
    try:
        states, _, size = states_without_gain(_history(root))
        return size > 0 and states >= AFTER_FLAT_STATES
    except Exception as error:  # noqa: BLE001 - another fix round, as before
        degraded("flat_sprint", error)
        return False


def why(root: str | Path) -> str:
    """The reason the sprint ends, with the criteria the latest measurement still fails. Never raises."""
    try:
        from app.graph.sprint_time_budget import still_failing

        states, best, size = states_without_gain(_history(root))
        failing = still_failing(root)
    except Exception as error:  # noqa: BLE001 - the reason without its numbers
        degraded("flat_sprint.why", error)
        return SAID
    return (f"{SAID}: {states} product states in a row measured no better than the best, {best} of {size} acceptance "
            "tests passing; the fix loop ends and the best attempt goes on with what it leaves unresolved"
            + (f"; still failing: {', '.join(failing)}" if failing else ""))


def note(root: str | Path, state: Any, stage: str) -> str:
    """`why`, recorded in the run's transcript so the audit sees the rule fire. Never raises."""
    said = why(root)
    logger.warning("%s: %s", stage, said)
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), stage, RECORD_KIND, message=said,
               sprint=(state or {}).get("current_sprint_index", 0), round=(state or {}).get("test_round", 0))
    except Exception as error:  # noqa: BLE001 - the loop ends whether or not it is recorded
        degraded("record.flat_sprint", error)
    return said


__all__ = ["AFTER_FLAT_STATES", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "enabled", "flat", "note",
           "states_without_gain", "why"]


declare_switch("FLAT_MEASUREMENTS_END_THE_SPRINT", "Efficiency", signal=SAID, record=RECORD_KIND,
               review_by="2027-01-15")
