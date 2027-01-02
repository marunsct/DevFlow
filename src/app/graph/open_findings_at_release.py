"""The review findings still open when the product is released, at the severity they were first raised at.

Measured on one run: the milestone review raised "the page deletes every record on a fresh visit" as blocking; a
filter recorded it as minor because every test passed; the next two rounds' reviewer, shown it as a recorded risk,
called it minor itself; the Sprint Record listed it as a known issue at release - and the release's gaps, its verdict
and its delivery notes said nothing. The product was delivered, and a second computer erased the person's list.

A review finding open at the end of the last sprint reaches the release here when either

- a filter of the review moved it below the severity its reviewer gave it, or the gate went on past it while it was
  of a gating severity: the release names the severity it was raised at; or
- its words say the product destroys what a person stored (`app.agents.data_loss_findings`).

Such a finding that was ever of a gating severity, and says stored data is destroyed, blocks (`DESTROYS_STORED_DATA`):
a reviewer said it must not ship and nothing since showed otherwise. Every other one is a note
(`LEFT_BELOW_ITS_SEVERITY`, `ACCEPTED_PAST`, `SAYS_STORED_DATA_IS_LOST`), named to the reader in the reviewer's own
words, since a finding filtered on a green suite was more often wrong than right (`app.completion_verdict`). Adopted
specialist advice still not built has its own release line, and is named here only when it says stored data is
destroyed. Only the last attempt of the last sprint is read: an earlier sprint's finding may have been taken and fixed
by the sprint after it. Never raises.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterable, Mapping

from app.agents.claimed_missing import present_files_claimed_missing
from app.agents.data_loss_findings import GATING, says_stored_data_is_destroyed
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: LF.2107, off until measured: a finding of a gating severity still open holds the release once (`to_hold_for`).
ON_BY_DEFAULT = False
#: The state key that says the release was held once for such findings: never again in the run.
HELD_ONCE = "gating_findings_held_the_release"
#: How the work order of that one pass opens, in the release's revision comments the lead's planning reads.
HELD_SAID = ("The release is held once for a review finding of a gating severity still open; correct what it names "
             "in the product, and keep every acceptance test passing - except one that asserts what the brief's own "
             "words rule out: the brief decides, and that test is revised with the product")

#: How each kind of line opens; `app.completion_verdict` reads them.
DESTROYS_STORED_DATA = "A review finding that the product destroys stored data is still open at release"
LEFT_BELOW_ITS_SEVERITY = "A review finding filtered below its severity is still open at release"
ACCEPTED_PAST = "A review finding of a gating severity is still open at release"
SAYS_STORED_DATA_IS_LOST = "A review finding says the product loses stored data, still open at release"

#: Sources whose open findings reach the release by their own line already: adopted specialist advice still not built
#: (`advice_open_gaps`). Named here only when they say stored data is destroyed.
_NAMED_ELSEWHERE = frozenset({"advice"})

#: The Sprint Record's dispositions of a finding no later round settled.
_STILL_OPEN = ("open", "known issue at release")


def _last_attempt(attempts: Iterable[Any]) -> Mapping[str, Any] | None:
    """The last recorded attempt of the last sprint."""
    recorded = [a for a in attempts or () if isinstance(a, Mapping)]
    if not recorded:
        return None
    last = max(int(a.get("sprint_index", 0) or 0) for a in recorded)
    return [a for a in recorded if int(a.get("sprint_index", 0) or 0) == last][-1]


def _the_sprint_released(state: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """The attempt of the sprint being released: as recorded, or - when its record is not written yet - its findings
    disposed of as the record will dispose of them.

    The release runs after the last sprint is accepted and before the run's end records that sprint's attempt
    (`nodes.closing.complete_node`). Measured on one release candidate: the last sprint's milestone review raised a
    major finding no test showed, the sprint was accepted past it, and the release read no attempt for that sprint and
    named nothing; on a run of several sprints it read the sprint before, whose findings the last may have fixed.
    """
    recorded = [a for a in state.get("sprint_attempts") or () if isinstance(a, Mapping)]
    current = int(state.get("current_sprint_index", 0) or 0)
    if any(int(a.get("sprint_index", 0) or 0) == current and a.get("status") == "Completed" for a in recorded):
        return _last_attempt(recorded)
    from app.sprint.record import with_dispositions

    findings = [f for f in state.get("sprint_findings") or () if isinstance(f, Mapping)]
    return {"sprint_index": current, "findings": with_dispositions(
        findings, completed=True, more_sprints=False, reviews=state.get("sprint_reviews"))}


def _filtered_from_gating(root: str | Path) -> list[dict[str, Any]]:
    """Each finding a review filter moved from a gating severity to one below it, or dropped."""
    from app.acceptance.check_findings import FILE

    path = Path(root) / FILE
    if not root or not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if (isinstance(row, dict) and row.get("kind") == "filtered"
                and str(row.get("severity_before") or "").lower() in GATING
                and str(row.get("severity_after") or "").lower() not in GATING):
            rows.append(row)
    return rows


def at_release(state: Mapping[str, Any], root: str | Path) -> list[str]:
    """One release line per review finding still open at the end that was filtered below its severity, or that says
    the product destroys stored data; [] when none. Never raises."""
    try:
        attempt = _the_sprint_released(state)
        if attempt is None:
            return []
        from app.agents.repeated_findings import same_finding

        from app.graph import said_earlier

        filtered = _filtered_from_gating(root)
        shipped = said_earlier.AtRelease(root)
        lines: list[str] = []
        said: list[str] = []
        for finding in attempt.get("findings") or []:
            if not isinstance(finding, Mapping) or finding.get("disposition") not in _STILL_OPEN:
                continue
            text = " ".join(str(finding.get("description") or "").split())
            if not text or any(same_finding(text, earlier) for earlier in said):
                continue
            severity = str(finding.get("severity") or "unrated").lower()
            row = next((row for row in filtered if same_finding(text, str(row.get("text") or ""))), None)
            # The reviewer's own words: a filter may have put its reason in front of them.
            words = " ".join(str(row.get("text") or "").split()) if row is not None else text
            raised = str(row.get("severity_before")).lower() if row is not None else ""
            # Files it calls missing are there now: written after the review, or never seen by it (LF.2285).
            if present_files_claimed_missing(words, root):
                continue
            source = str(finding.get("source") or "review")
            destroys = says_stored_data_is_destroyed(f"{words} {finding.get('remediation') or ''}")
            if source in _NAMED_ELSEWHERE and not destroys:
                continue
            # Accepted past while of a gating severity: the gate held no longer, not the reviewer.
            gated = raised or (severity if severity in GATING else "")
            if not gated and not destroys:
                continue
            said.append(text)
            at = f"[{gated or severity}]" + (f", recorded {severity}" if raised and raised != severity else "")
            opening = (DESTROYS_STORED_DATA if destroys and gated else SAYS_STORED_DATA_IS_LOST if destroys
                       else LEFT_BELOW_ITS_SEVERITY if raised else ACCEPTED_PAST)
            remediation = " ".join(str(finding.get("remediation") or "").split())
            line = (f"{opening} ({source} review, {at}): {words}"[:900]
                    + (f" - suggested: {remediation}"[:300] if remediation else ""))
            # Said of an earlier product, it is printed apart and holds nothing (LF.2586).
            lines.append(shipped.sentence(line, text))
        return lines
    except Exception:  # noqa: BLE001 - the release goes on with the gaps it has
        logger.debug("Could not read the review findings still open at release", exc_info=True)
        return []


def enabled() -> bool:
    """Whether a finding of a gating severity still open holds the release once (`GATING_FINDING_HOLDS_RELEASE`)."""
    return is_on("GATING_FINDING_HOLDS_RELEASE", ON_BY_DEFAULT)


#: The release lines that hold it: a finding the sprint was accepted past at its gating severity, or one ever gating
#: that says the product destroys stored data. One a review filter moved below its severity on a green suite does not:
#: such a finding was more often wrong than right (`app.completion_verdict`).
_HOLDS = (ACCEPTED_PAST, DESTROYS_STORED_DATA)


def to_hold_for(state: Mapping[str, Any], root: str | Path) -> list[str]:
    """The release lines of the gating findings still open that hold the release; [] when the switch is off, the
    release was held for them once already in this run, or there are none. Never raises.

    Measured on a delivered product: a milestone review's major finding a check could have confirmed (a method the
    declared language version does not have) shipped as a note, and the run was never sent back for it.
    """
    if not enabled() or state.get(HELD_ONCE):
        return []
    return [line for line in at_release(state, root) if line.startswith(_HOLDS)]


__all__ = ["ACCEPTED_PAST", "DESTROYS_STORED_DATA", "HELD_ONCE", "HELD_SAID", "LEFT_BELOW_ITS_SEVERITY", "ON_BY_DEFAULT",
           "SAYS_STORED_DATA_IS_LOST", "at_release", "enabled", "to_hold_for"]


#: Why it is deployed on although its code default is off (the declaration's `on`).
ON_BY_OWNER_DECISION = ("owner 12-09: the review ranked it adopt-now, so it is on; off at once if a run it fires in "
                        "loses a hidden test or the extra sprint pass costs more than the finding is worth")
declare_switch("GATING_FINDING_HOLDS_RELEASE", "Review gates", on=ON_BY_OWNER_DECISION, signal=HELD_SAID,
               review_by="2027-01-15")
