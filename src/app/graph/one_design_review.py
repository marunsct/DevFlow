"""The design is reviewed once and revised once; what is still open after that is settled, not reviewed again (LR.42
D3, behind `ONE_DESIGN_REVIEW`).

Measured before it (docs/measuring.md, D1+D2 and D3): every run of two families escalated at the second design review,
and the second review raised findings the first had not - a whole review and revision for each, on a document the
acceptance suite, written from the brief, goes on to judge anyway. The design escalation already builds from the latest
specification and records what is open as known risks (`app.graph.escalation`), and with `SETTLE_SPEC_CONTRADICTIONS`
settles the contradictions among them in one call.

So after the first review and one revision the reviewer is not asked again. The workflow's own design checks, asked
again of the revised specification (`_THE_HARNESS_S_DESIGN_CHECKS`), decide instead.

A second gate paired statements that seemed to deny each other by their words. It is gone (M2.50): it named more than
a thousand pairs, and of the several hundred read, over nine corrections of single wordings, none was a contradiction
that mattered; each was an escalation, a ruling read by every later stage, or a gap in the delivery. Statements
that disagree are found by a model that reads them, before the first review (`app.graph.specification_meaning`), and
a revision's are brought into line with the rest (`app.graph.design_revision_cross_checked`).

Nothing open: the specification is approved. Anything open goes to the design escalation as its findings, so it is
recorded as a known risk, or settled there. An efficiency change with a quality risk - a second review can catch an
error the revision brings in - so a switch, measured on hidden scores and design minutes.
"""
from __future__ import annotations

from app.switches import BUILT_SWITCHES_GO_ON, declare_switch, is_on

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: The words its decision gives, written to the run's decision record, which the audit's switch-firing check reads.
SAID = "revised once and not reviewed again"


def enabled() -> bool:
    return is_on("ONE_DESIGN_REVIEW", ON_BY_DEFAULT)


def applies(revisions: int) -> bool:
    """Whether this review is the second: on, and the specification has been revised once since the first."""
    try:
        return enabled() and int(revisions or 0) >= 1
    except (TypeError, ValueError):
        return False


__all__ = ["ON_BY_DEFAULT", "SAID", "applies", "enabled"]


declare_switch("ONE_DESIGN_REVIEW", "Efficiency", on=BUILT_SWITCHES_GO_ON, signal=SAID, review_by="2027-01-15")
