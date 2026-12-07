"""A round that found only test defects must not spend the product's budget.

One run failed after three remediation attempts with a working product:
43 of its 43 unit tests passed, all five features the brief names were built,
and the cross-file checks found one stranded spec and a 518-line product
against a 500-line cap. Of the eleven defects it spent those attempts on,
seven were in `ui.pw.test.mjs` - the Playwright suite the run had just written
- and its entire second attempt was that file and nothing else:

    round 1   2 in app.js, 2 in ui.pw.test.mjs
    round 2   0 in app.js, 3 in ui.pw.test.mjs
    round 3   2 in app.js, 2 in ui.pw.test.mjs

A suite settling down is not the product failing.
"""

from __future__ import annotations

import types

import pytest

from app.graph.workflow import _a_round_that_found_a_product_defect
from app.sprint import (
    ROUNDS_PER_ATTEMPT_CEILING,
    Defect,
    RemediationLimitExceeded,
    record_test_run,
    start_remediation,
)


def _defect(*files: str, description: str = "a failure") -> Defect:
    return Defect(
        description=description,
        severity="major",
        reproduction_steps="run the suite",
        expected_behavior="it passes",
        actual_behavior="it fails",
        affected_files=list(files),
        owner="testing",
        regression_test_required=False,
    )


def _round(cycle, defects, *, charge=None):
    if charge is None:
        charge = _a_round_that_found_a_product_defect(defects)
    return record_test_run(
        cycle,
        command=["specialist", "testing", "round"],
        passed=not defects,
        summary=f"{len(defects)} defect(s)",
        new_defects=defects,
        charge_the_budget=charge,
    )


# --- which rounds count ---------------------------------------------------


@pytest.mark.parametrize(("defects", "counts"), [
    ([_defect("task-manager/ui.pw.test.mjs"), _defect("app.test.mjs")], False),
    ([_defect("task-manager/ui.pw.test.mjs"), _defect("task-manager/app.js")], True),
    # An unlocated defect is not known to be only the tests: silence is not good news.
    ([_defect()], True),
    ([], True),
], ids=["only-test-files", "one-product-file", "no-file-named", "clean-round"])
def test_only_a_round_known_to_be_test_defects_alone_does_not_count(defects, counts) -> None:
    assert _a_round_that_found_a_product_defect(defects) is counts


# --- what that does to the budget ----------------------------------------


@pytest.mark.parametrize(("files", "rounds", "attempt", "escalated"), [
    (["task-manager/ui.pw.test.mjs"], 3, 0, False),  # one run's shape: under the old rule this escalated
    (["task-manager/app.js"], 3, 3, True),
    (["ui.pw.test.mjs", "app.js"], 1, 1, False),  # a mixed round is a product round
], ids=["test-only-rounds", "product-rounds", "mixed-round"])
def test_only_product_rounds_spend_the_sprint_s_attempts(files, rounds, attempt, escalated) -> None:
    cycle = start_remediation("a sprint", max_attempts=3)
    for _ in range(rounds):
        cycle = _round(cycle, [_defect(name) for name in files])

    assert (cycle.attempt, cycle.escalated) == (attempt, escalated)


def test_a_suite_that_never_settles_is_still_bounded() -> None:
    """Not charging a round has to have a floor, or a flaky suite loops for
    ever."""
    cycle = start_remediation("a sprint", max_attempts=3)
    ceiling = 3 * ROUNDS_PER_ATTEMPT_CEILING

    with pytest.raises(RemediationLimitExceeded) as raised:
        for _ in range(ceiling + 2):
            cycle = _round(cycle, [_defect("ui.pw.test.mjs")])

    assert "the suite is not settling" in str(raised.value)


@pytest.mark.parametrize(("attempts", "rounds_allowed"), [(2, 4), (5, 10)])
def test_the_ceiling_follows_the_sprint_s_attempts(attempts, rounds_allowed) -> None:
    """A second copy of the number is how two limits drift apart."""
    cycle = start_remediation("a sprint", max_attempts=attempts)
    for _ in range(rounds_allowed):
        cycle = _round(cycle, [_defect("ui.pw.test.mjs")])

    with pytest.raises(RemediationLimitExceeded):
        _round(cycle, [_defect("ui.pw.test.mjs")])


def test_a_passing_round_still_clears_nothing_unexpected() -> None:
    """A clean round after the defect was fixed costs nothing.

    The defect is marked fixed first, as `defect_remediation` does. A clean round
    over a defect still open is a different case, and it is charged - see
    `test_a_defect_left_open_under_green_rounds`."""
    from app.sprint import mark_defect_fixed

    cycle = start_remediation("a sprint", max_attempts=3)
    cycle = _round(cycle, [_defect("app.js")])
    cycle = mark_defect_fixed(cycle, 0, regression_test="app.test.js")
    cycle = _round(cycle, [])

    assert cycle.attempt == 1
    assert not cycle.escalated
