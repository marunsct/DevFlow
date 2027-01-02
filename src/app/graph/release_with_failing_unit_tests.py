"""A product the locked suite accepts is released with its failing unit tests recorded, not held back until the run stops (behind `RELEASE_WITH_FAILING_UNIT_TESTS`).

Measured on a small-model run: the acceptance suite passed every criterion but one a dispute had already
deferred, and the hidden tests passed 9 of 9, yet the run ended as failed. The only thing failing was the
project's own unit tests, which the same model had written and could not make pass: each fixer gave up or was
reverted for breaking a test that passed. The release gate held the product back for them, each hold sent the last
sprint round again, each round ended in an escalation, and the escalation budget ran out ("not converging").

The unit tests do ship with the product, so a failure is not hidden: it becomes a gap in the run's record
(`completion_gaps`), named with the tests, like a deferred criterion. It is released this way only when
the only thing failing is the project's own unit tests - never when a criterion fails, the suite does not run, or
the handoff is not ready - and when the harness has already given those tests its chances: a sprint was accepted
at an escalation with those same tests open, or the release has already held the product back as often as it may.

An issue set aside for another reason is not that acceptance: measured on one stored release, 14 failing unit tests
shipped on the first attempt because `known_issues` held something, and `known_issues` also holds design findings,
settled ones included, and the note that the sprint plan is the harness's.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.switches import BUILT, declare_switch, is_on

#: Off in code like every switch; the compose file turns it on (the owner's baseline rule).
ON_BY_DEFAULT = False


def enabled() -> bool:
    return is_on("RELEASE_WITH_FAILING_UNIT_TESTS", ON_BY_DEFAULT)


def accepted_at_an_escalation(unit_failures: Sequence[str], accepted: Sequence[str] | None) -> bool:
    """Whether an escalation accepted a sprint with every one of these tests open."""
    return bool(unit_failures) and set(unit_failures) <= set(accepted or [])


def may_ship(
    unit_failures: Sequence[str], failing: Sequence[str], *, accepted_at_an_escalation: bool,
    release_attempts: int, most_release_attempts: int,
) -> bool:
    """Whether the release goes ahead although the project's own unit tests fail."""
    if not enabled() or not unit_failures or list(failing) != list(unit_failures):
        return False
    return accepted_at_an_escalation or release_attempts >= most_release_attempts


#: What every such gap says, whatever it names: the release finds its own line by it.
SHIPS_FAILING = "of the project's own unit tests still fail and ship failing"


def gap(unit_failures: Sequence[str], said: Mapping[str, str] | None = None) -> str:
    """The gap naming each test that ships failing, with the first line of what it said (`said`) where known."""
    first = {name: text for name, text in (said or {}).items() if text}
    named = "; ".join(f"{name}: {first[name]}" if name in first else str(name) for name in unit_failures[:6])
    more = f" and {len(unit_failures) - 6} more" if len(unit_failures) > 6 else ""
    return (
        f"{len(unit_failures)} {SHIPS_FAILING} (the locked acceptance "
        f"suite passes; the fixes did not close them): {named}{more}."
    )


declare_switch("RELEASE_WITH_FAILING_UNIT_TESTS", BUILT)
