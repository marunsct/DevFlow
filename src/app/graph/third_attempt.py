"""A defect two fixes have failed is sent a third fixer only with something new in hand (deep review 2026-11-29 item 2,
behind `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW`, off until measured).

Measured before it, over 13 runs: attempts at one defect fixed 23 of 63 at the first, 5 of 19 at the second and 0 of
11 at the third or later; a visit that fails runs to its call budget, about 4.8 model minutes against 1.5 for one that
fixes. A third fixer shown what the second was shown - the same failure, the same files - writes what the second wrote.

With the switch on, before the fixer of a defect whose problem has failed `AFTER` fixes or more over the run
(`web_tools_after_two_failed_fixes.failed_fixes`: the fix journal's count by the problem, or the cycle's own, whichever
says more), the harness asks whether anything is new since its last attempt (`what_is_new`):

- **its failure changed**: what its tests print now differs from what the last attempt sent was shown (`FILE`, kept per
  problem in the workspace; numbers of four or more digits, durations, clock times, long hex ids and the revert notes
  set aside). A new failure also brings its own lookup: lookups are made once per distinct error (`stuck_lookup`);
- **a diagnosis made since its last failed fix** is in the fix journal (`cause_journal`);
- **a fix kept for it** waits to be replayed (`kept_fix_candidates`);
- **a cause its stack pack knows** is on it that no attempt was shown (`defect_budget`);
- **a unit test a put-back change broke, never shown to the tool-using fixer** (`what_a_revert_broke.out_of_date_untried`,
  LF.2091): the fixer sent is then the tool-using one (`to_the_tool_using_fixer`), which can change a unit test that
  asserts what the defect replaces; a rewrite of the product's files would be put back for it again.

Nothing new: no fixer is sent. The defect is left open with that reason (ledger `left open`, and one `RECORD_KIND`
transcript record, the switch's firing signal), and where it is a criterion's - its tests are locked tests - and a
dispute may be held now, the QA lead judges its failing tests first (`acceptance_dispute`), as a fixer that says a
locked test cannot pass is heard. A defect the others wait on (one that stops the product building or starting, or
the foundation smoke's) is always sent: everything else depends on it.

How it meets the other mechanisms of a third attempt: the diagnosis before a third fix (`DIAGNOSE_A_RECURRING_CAUSE`)
and a stuck defect's candidates (`CANDIDATE_FIXES_WHEN_STUCK`) run inside the fix stage, so a defect held here is
given neither; measure it with that in mind (docs/measuring.md M-LF.1661). Nothing here names a language, a framework
or a runner. Never raises: on any doubt the fixer is sent.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from pathlib import Path
from typing import Any

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "THIRD_ATTEMPT_NEEDS_SOMETHING_NEW"
#: `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW` set to on or off overrides this.
ON_BY_DEFAULT = False
#: Failed fixes of a defect's problem after which its next fixer needs something new.
AFTER = 2
#: What each problem's last attempt sent was shown, by a fingerprint of its failure.
FILE = ".harness/attempts-shown.json"
#: The transcript record of a defect held, and its words (the switch's firing signal).
RECORD_KIND = "third_attempt"
SAID = "Not sent a further fixer: its fixes failed and nothing is new since the last one"

_WRITING = threading.Lock()
#: What changes between two measurements of the same failure: long numbers, durations, clock times, long hex ids.
_VARYING = re.compile(
    r"\b\d+(?:\.\d+)?\s?(?:ms|s|sec|secs|seconds|m|min)\b|\b\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?\b|\b[0-9a-f]{8,}\b"
    r"|\d{4,}", re.I)


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


def _key(defect: Any) -> str:
    from app.graph import cause_journal, kept_fix_candidates

    return cause_journal.problem_of(defect) or kept_fix_candidates.defect_key(defect)


def failure_seen(root: str | Path | None, defect: Any, others: Any = ()) -> str:
    """A fingerprint of the failure a fixer of `defect` is shown now (`fresh_evidence.actual_behavior_now`), what varies
    between two measurements of one failure and the revert notes set aside."""
    from app.graph import fresh_evidence

    text = fresh_evidence.actual_behavior_now(root, defect, others)
    text = fresh_evidence._A_REVERT_LINE.sub("", text)
    text = " ".join(_VARYING.sub("#", text).split()).lower()
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()[:16]


def _read(root: str | Path) -> dict[str, Any]:
    try:
        found = json.loads((Path(root) / FILE).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def _remember(root: str | Path, defect: Any, seen: str) -> None:
    with _WRITING:
        shown = _read(root)
        shown[_key(defect)] = seen
        path = Path(root) / FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(shown, indent=1) + "\n", encoding="utf-8")


def what_is_new(root: str | Path, cycle: Any, index: int) -> str:
    """What defect `index` has now that its last attempt did not, in a few words; "" when nothing."""
    from app.graph import cause_journal, kept_fix_candidates
    from app.graph.defect_budget import _a_cause_no_attempt_has_seen

    defect = cycle.defects[index]
    last = _read(root).get(_key(defect))
    if not last:
        return "no record of what its last attempt was shown"
    if failure_seen(root, defect, cycle.defects) != last:
        return "its failure changed since its last attempt"
    if cause_journal.diagnosed_since_the_last_failure(root, defect):
        return "a diagnosis made since its last failed fix"
    if kept_fix_candidates.held_for(root, defect):
        return "a fix kept for it waits to be measured again"
    if _a_cause_no_attempt_has_seen(cycle, index):
        return "a cause its stack pack knows, which no attempt was shown"
    return _the_tool_using_route_untried(root, defect)


def _the_tool_using_route_untried(root: str | Path, defect: Any) -> str:
    from app.graph import what_a_revert_broke

    return what_a_revert_broke.out_of_date_untried(root, defect)


def to_the_tool_using_fixer(root: str | Path | None, cycle: Any, index: int) -> str:
    """Why defect `index`'s next fixer is the tool-using one and not the one-shot rewrite, "" when not; "" when off
    (LF.2091). With the switch on, a defect past `AFTER` failed fixes is sent on only with something new; a put-back
    change that broke a unit test the tool-using fixer was never shown is new only to that fixer, which can change
    a unit test that is out of date - a rewrite of the product's files would be put back for it again. Never raises:
    on any doubt the fixer is chosen as before."""
    if not enabled() or not root:
        return ""
    try:
        from app.graph.web_tools_after_two_failed_fixes import failed_fixes

        if failed_fixes(cycle, index, root) < AFTER:
            return ""
        return _the_tool_using_route_untried(root, cycle.defects[index])
    except Exception:  # noqa: BLE001 - chosen as before
        logger.debug("Could not tell whether the tool-using fixer is the one to send", exc_info=True)
        return ""


def held(root: str | Path | None, cycle: Any, index: int) -> str:
    """Why defect `index` is sent no fixer now, or "" when it may be; "" when off. Never raises: on any doubt the fixer
    is sent."""
    if not enabled() or not root:
        return ""
    try:
        from app.acceptance.foundation_smoke import is_a_smoke_defect
        from app.graph.start_first import is_a_start_defect
        from app.graph.web_tools_after_two_failed_fixes import failed_fixes

        defect = cycle.defects[index]
        failed = failed_fixes(cycle, index, root)
        if failed >= AFTER and not is_a_start_defect(defect) and not is_a_smoke_defect(defect) \
                and not what_is_new(root, cycle, index):
            return (f"left open: {failed} fixes of it failed and nothing is new since the last one - the same failure, "
                    "no diagnosis since, no kept fix, no cause its stack pack knows that no attempt was shown")
        return ""
    except Exception:  # noqa: BLE001 - the fixer is sent, as before
        logger.debug("Could not tell whether a defect has anything new for its next fixer", exc_info=True)
        return ""


def sent(root: str | Path | None, cycle: Any, index: int) -> None:
    """Remember what the fixer now sent to defect `index` is shown, for its next attempt to be compared with; nothing
    when off. Never raises."""
    if not enabled() or not root:
        return
    try:
        _remember(root, cycle.defects[index], failure_seen(root, cycle.defects[index], cycle.defects))
    except Exception:  # noqa: BLE001 - the next attempt is sent, having no record to compare with
        logger.debug("Could not remember what a fixer was shown", exc_info=True)


def left_open(state: Any, cycle: Any, index: int, stage: str, why: str) -> dict[str, Any]:
    """The update for defect `index` held with `why`: noted and recorded, and handed to the QA lead when its tests are
    a criterion's locked tests and a dispute may be held now; else the round goes on past it."""
    from app.observability import defect_ledger

    defect = cycle.defects[index]
    defect_ledger.note("left open", stage, defect=defect, round_=state.get("test_round", 0), index=index,
                       sprint=state.get("current_sprint_index", 0), detail=why)
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), stage, RECORD_KIND, message=SAID, detail=why)
    except Exception:  # noqa: BLE001 - held unrecorded
        logger.debug("Could not record a defect held for want of anything new", exc_info=True)
    try:
        from app.graph.first_failure import _its_criteria
        from app.graph.workflow import _a_dispute_may_be_held_now, _handing_on

        criteria = sorted(_its_criteria(defect))
        if criteria and not state.get("fix_batch") and _a_dispute_may_be_held_now(state):
            return _handing_on(
                stage="acceptance_dispute", dispute_returns_to="test_and_triage", fix_base_commit="",
                defect_cursor=index + 1,
                dispute_reason=(f"Fixes of {', '.join(criteria)} failed {AFTER} times or more, and nothing is new "
                                "since the last one: the same failure, no diagnosis since, no kept fix. Judge whether "
                                "each of its failing locked tests can pass for a product that meets its criterion."))
    except Exception:  # noqa: BLE001 - the round goes on past it
        logger.debug("Could not hold a dispute for a defect with nothing new", exc_info=True)
    return {"defect_cursor": index + 1}


__all__ = ["AFTER", "FILE", "NAME", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "enabled", "failure_seen", "held",
           "left_open", "sent", "to_the_tool_using_fixer", "what_is_new"]


declare_switch("THIRD_ATTEMPT_NEEDS_SOMETHING_NEW", "Recurring causes", signal=SAID, record=RECORD_KIND,
               review_by="2027-01-15")
