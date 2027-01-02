"""Before a fix is undone for a locked test, the test is run again, on the product after the fix and before it.

Measured: a page test that fails now and then on an unchanged product undid four fixes whole and half of a fifth in half
an hour, each "breaking" it, after the harness had itself recorded it as unstable.

A test already seen passing and failing on one product (`acceptance/seen_both_ways.py`) breaks nothing. Where a fix
that would be undone broke only locked tests, and few, the suite runs once more on the product as the fix left it: one
that passes now is unstable. One that fails again is run on the product as it was before the fix: failing there too, it
was not the fix; and it is unstable only when its pass was measured on that very product, not before an earlier fix that
could not be measured (LF.2568). What is left is what the fix broke. Two suite runs at most, only where a fix is about to be undone.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app import ci
from app.acceptance import seen_both_ways
from app.acceptance.unstable import fingerprint
from app.observability.degraded import degraded

logger = logging.getLogger(__name__)

_LOCKED = "acceptance: "
#: A fix that broke more locked tests than this broke the product: nothing is run again.
MOST_RUN_AGAIN = 3


def without_the_unstable(root: str, broken: list[str]) -> list[str]:
    """`broken` less the locked tests the harness has seen both pass and fail on one product."""
    known = set(seen_both_ways.unstable(root, [item.removeprefix(_LOCKED) for item in broken if item.startswith(_LOCKED)]))
    if known:
        logger.warning("Not counted against the fix, seen passing and failing on one product: %s", "; ".join(sorted(known)))
    return [item for item in broken if not (item.startswith(_LOCKED) and item.removeprefix(_LOCKED) in known)]


def worth_running_again(broken: list[str], after: Any) -> bool:
    """Whether a second look can change what becomes of the fix: it broke only locked tests, few, and the product runs."""
    return (0 < len(broken) <= MOST_RUN_AGAIN and all(item.startswith(_LOCKED) for item in broken)
            and not str(getattr(after, "problem", "") or ""))


def _measured(root: str) -> tuple[dict[str, str], Any]:
    """The locked suite's outcomes, run now whatever was measured before, and its result; {} when it could not be
    taken. Not saved, and the runner's report on disk is put back: the last measurement stands."""
    from app.acceptance import measured_once, suite

    command = suite._command(root)
    report = Path(root) / command[2] / command[1] if command else None
    kept = report.read_bytes() if report is not None and report.is_file() else None
    try:
        with measured_once.measured_again():
            result = suite.run(root, save=False)
    finally:
        if kept is not None and report is not None:
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_bytes(kept)
    return (ci.outcomes_of(result.report.tests) if result.ran and not result.unmeasured else {}), result


def _passes(outcomes: dict[str, str], item: str) -> bool | None:
    """Whether the locked test `item` passes in `outcomes`; None when it is not there."""
    same = ci.the_same_test(outcomes, item.removeprefix(_LOCKED))
    return all(outcomes[key] == "passed" for key in same) if same else None


def _before_the_fix(root: str, base: str) -> tuple[dict[str, str], str]:
    """The suite's outcomes on the product as it was at `base`, and that product's fingerprint; the workspace is left as the fix left it, uncommitted.

    The fix is committed to be put back; no outcomes when it could not be, with the workspace as it was."""
    whole = ci.commit(root, "A fix as written, while what it broke is run on the product before it")
    if not whole or whole == base:
        return {}, ""
    try:
        if not ci.revert_to(root, base):
            return {}, ""
        product = fingerprint(root)  # before the suite runs, which may leave files
        return _measured(root)[0], product
    finally:
        if not (ci.revert_to(root, whole) or ci.revert_to(root, whole)):
            raise RuntimeError("the fix could not be put back after the product before it was measured")
        # As a fix leaves it: its changes in the workspace, the last commit the one it started from.
        ci._git(root, "reset", "--quiet", base)


def what_it_broke(root: str, base: str, broken: list[str], after: Any, measured_on: str = "") -> list[str]:
    """Those of `broken` the fix broke, each run again; `after` takes the outcome of one that passes now. `measured_on`:
    the product their pass was measured on (`ci.Snapshot.product`). Never raises: `broken` as it was."""
    if not worth_running_again(broken, after):
        return broken
    try:
        now, result = _measured(root)
        passing = [item for item in broken if _passes(now, item)]
        for item in passing:
            after.acceptance.update({key: "passed" for key in ci.the_same_test(after.acceptance, item.removeprefix(_LOCKED))})
        seen_both_ways.marked(root, [item.removeprefix(_LOCKED) for item in passing],
                              "it failed after a fix and passed when run again on the same product")
        if passing:
            # The later measurement of this product is the one that stands.
            from app.acceptance import suite

            suite._keep_the_result(root, result)
        left = [item for item in broken if item not in passing]
        if not left or not now:
            return left
        was, product = _before_the_fix(root, base)
        not_the_fix = [item for item in left if _passes(was, item) is False]
        if product and product == measured_on:
            seen_both_ways.marked(root, [item.removeprefix(_LOCKED) for item in not_the_fix],
                                  "it passed once before a fix and failed when run again on that same product")
        return [item for item in left if item not in not_the_fix]
    except Exception as error:  # noqa: BLE001 - judged on the one measurement, as before
        degraded("broken_tests_run_again", error)
        return broken


__all__ = ["MOST_RUN_AGAIN", "what_it_broke", "without_the_unstable", "worth_running_again"]
