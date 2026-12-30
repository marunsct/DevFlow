"""A sprint's fixing ends after two fix rounds in a row that close no defect and change no check (LF.2440, behind
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`, Efficiency group, off).

Measured over a frozen week of runs: 353 of 826 fix rounds closed no defect (1,459 of 3,373 fix-round minutes), and the
runs with ten or more fix stages passed 41 of 42 of their hidden tests anyway: run length and hidden score were
unrelated. The rules beside this one end an *attempt* - after one round that closed nothing on an unchanged product
(`unchanged_fix_round`), or two that changed no test (`findings_on_a_check`, arm C) - and an ended attempt is planned
again, so the next attempt's rounds start from the same place.

So, with the switch on, each test round notes the attempt's state: how many of its defects are closed, and one
fingerprint of every test's and check's outcome (`findings_on_a_check.state_fingerprint`). When the two rounds before
this one, of the same attempt, closed exactly as many and measured the same fingerprint, the two fix rounds between
them closed nothing and changed no check: the sprint is not sent to a third fix round, nor planned again. It goes where
a stopped sprint goes (`triage._replan_or_escalate` with no re-plan: the end-of-attempt decision may still settle it or
put the best attempt back; otherwise the escalation, which accepts it with the failing criteria deferred or stops it),
and the defects still open are named in what is handed on.

Stated on checks and defects only: nothing about any language, framework or product. A round that measured nothing
(no test outcome, no check) never ends it. A test round entered again after a pause answers as it did the first time.

Efficiency, not quality: kept only if measured runs hold every hidden and quality test within 5 points.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Mapping, Sequence

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING"
#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False

#: The words its decision gives, which the audit's switch-firing check reads.
SAID = "two fix rounds in a row closed no defect and changed no check, so the sprint's fixing ends"

#: The transcript record written when it ends a sprint's fixing.
RECORD_KIND = "fixing_closed_nothing"

#: Each test round's state, by attempt and round.
ROUNDS = ".harness/fixing-closed-nothing.json"

#: How many open defects the reason names, and how much of each.
MOST_NAMED, NAMED_CHARACTERS = 5, 160


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


def closed(cycle: Any) -> int:
    """How many of the attempt's defects are closed: fixed, or a risk accepted with its reason."""
    from app.graph.unchanged_fix_round import CLOSED

    return sum(1 for defect in getattr(cycle, "defects", None) or [] if getattr(defect, "status", "") in CLOSED)


def two_rounds_closed_nothing(history: Sequence[Mapping[str, Any]], row: Mapping[str, Any]) -> bool:
    """Whether the two test rounds before `row`, of its attempt, closed as many defects and measured the same
    fingerprint as it: the two fix rounds between them closed nothing and changed no check. Pure."""
    if not row.get("fingerprint"):
        return False
    before = {int(entry.get("round", -9)): entry for entry in history if entry.get("attempt") == row.get("attempt")}
    earlier = [before.get(int(row["round"]) - step) for step in (1, 2)]
    return all(entry is not None and entry.get("fingerprint") == row["fingerprint"]
               and int(entry.get("closed", -1)) == int(row["closed"]) for entry in earlier)


def ends_the_sprint_s_fixing(repo_root: str | Path, cycle: Any, *, attempt: str, test_round: int,
                             checks: Mapping[str, bool] | None = None) -> bool:
    """Whether this test round ends the sprint's fixing instead of another fix round or another plan. Notes this
    round's state either way. False when the switch is off. Never raises."""
    if not enabled():
        return False
    try:
        from app.graph.findings_on_a_check import state_fingerprint, the_tests_now

        path = Path(repo_root) / ROUNDS
        try:
            history = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            history = []
        history = [entry for entry in history if isinstance(entry, dict)]
        again = next((entry for entry in history
                      if entry.get("attempt") == attempt and entry.get("round") == test_round), None)
        if again is not None:
            return bool(again.get("ended"))
        row = {"attempt": attempt, "round": test_round, "closed": closed(cycle),
               "fingerprint": state_fingerprint(the_tests_now(repo_root), checks or {})}
        row["ended"] = two_rounds_closed_nothing(history, row)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([*history, row][-40:]), encoding="utf-8")
        return bool(row["ended"])
    except Exception as error:  # noqa: BLE001 - another fix round, as before
        degraded("fixing_that_closes_nothing", error)
        return False


def why(cycle: Any) -> str:
    """The reason the sprint's fixing ends, naming the defects still open."""
    still = [" ".join(str(getattr(defect, "description", "") or "").split())[:NAMED_CHARACTERS]
             for defect in getattr(cycle, "defects", None) or [] if getattr(defect, "status", "") == "open"]
    named = "; ".join(still[:MOST_NAMED]) + (f"; and {len(still) - MOST_NAMED} more" if len(still) > MOST_NAMED else "")
    return f"{SAID}; still open: {named}" if named else SAID


def note(cycle: Any, state: Any, stage: str) -> str:
    """`why`, recorded in the run's transcript and the defect ledger so the audit sees the rule fire. Never raises."""
    said = why(cycle)
    logger.warning("%s: %s", stage, said)
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), stage, RECORD_KIND, message=said,
               sprint=(state or {}).get("current_sprint_index", 0), round=(state or {}).get("test_round", 0))
    except Exception as error:  # noqa: BLE001 - the fixing ends whether or not it is recorded
        degraded("record.fixing_closed_nothing", error)
    return said


__all__ = ["MOST_NAMED", "NAME", "ON_BY_DEFAULT", "RECORD_KIND", "ROUNDS", "SAID", "closed", "enabled",
           "ends_the_sprint_s_fixing", "note", "two_rounds_closed_nothing", "why"]


declare_switch("FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING", "Efficiency", signal=SAID, record=RECORD_KIND,
               review_by="2027-01-31")
