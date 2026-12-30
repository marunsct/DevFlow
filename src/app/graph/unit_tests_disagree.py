"""A fix that makes a locked test pass and breaks only unit tests is kept, and each is raised (behind `UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE`).

Measured on one run: a locked test asked for a JSON content type on a route, and a unit test written earlier asserted
that route's body was empty. Three fixes in a row made the locked test pass, broke the unit test and were reverted, so
the criterion could never be reached. The locked suite is the definition of done; the unit tests are the build's own.
`net_gain` weighs how many tests a fix gained, and left this one-for-one case to the revert.

The fix stays when every test it broke is a unit test, the unit runner still ran, the product builds and starts, and
at least one locked test went from failing to passing. A fix that broke a locked test, or made none pass, is judged as
before. What it broke is not hidden: each unit test becomes a defect naming the locked test it disagrees with, in the
next round's `review_defects`. Its description names only the unit test: a criterion's id there would have the
defect judged by that criterion's tests, which pass. A broken unit test can also be a real fault the locked suite does
not cover, so the defect says that too, and a fix that fails the locked test to suit the unit test is reverted.

Off until measured: a one-for-one keep reverses a measured threshold, on one run's evidence, and a locked test that
passes is no longer failing, so a wrong one is not brought to a dispute by this path.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.switches import BUILT, declare_switch, is_on

logger = logging.getLogger(__name__)

#: `UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE` set to on or off overrides this.
ON_BY_DEFAULT = False

STORE = ".harness/unit_tests_that_disagree.json"
#: Defects raised from one kept fix, as for any regression, and locked tests each one names.
MOST_DEFECTS = 6
MOST_LOCKED_NAMED = 3

_UNIT = "unit: "
_LOCKED = "acceptance: "


def enabled() -> bool:
    return is_on("UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE", ON_BY_DEFAULT)


def locked_tests_gained(broken: list[str], before: Any, after: Any, *, product_runs: bool) -> list[str]:
    """The locked tests that went from failing to passing, when a fix that broke `broken` stays for them; else []."""
    if not enabled() or not broken or not product_runs or before is None:
        return []
    if not all(str(item).startswith(_UNIT) for item in broken):
        return []  # a locked test, the build or the install: judged as before
    if not after.unit_ran or not after.acceptance_ran or not before.acceptance_ran:
        return []  # a unit runner that stopped is not a disagreement
    return sorted(
        f"{_LOCKED}{name}" for name, outcome in after.acceptance.items()
        if outcome == "passed" and name in before.acceptance and before.acceptance[name] != "passed"
    )


def writes_at_once_now_kept(root: str | Path, broken: list[str], after: Any, *, product_runs: bool) -> bool:
    """Whether a fix that broke only unit tests stays because writes made at the same moment, which the harness's
    probe last found lost, are now each kept: the probe is asked again of the fixed product. Never raises.

    Measured on one run: three fixes opened the store's connection for use on any thread; the probe then kept all 16
    creates sent at once, and each fix was reverted for one unit test that asserted the old call's exact arguments. The
    product shipped losing writes. Losing the user's writes outweighs a unit test the workers wrote; what it broke is
    raised as for a locked test gained. Always on: it changes what a run delivers (owner, 2026-11-05).
    """
    try:
        if not broken or not product_runs or not getattr(after, "unit_ran", False):
            return False
        if not all(str(item).startswith(_UNIT) for item in broken):
            return False  # a locked test, the build or the install: judged as before
        from app.acceptance import concurrent_write_probe

        if not concurrent_write_probe.lost_at_the_last_ask(root):
            return False
        return concurrent_write_probe.concurrent_write_errors(root) == []
    except Exception:  # noqa: BLE001 - judged as before
        logger.debug("Could not ask whether writes made at once are kept now", exc_info=True)
        return False


#: What a fix kept for writes made at once made pass, in place of the locked tests a defect names.
WRITES_AT_ONCE_KEPT = "WRITES_AT_ONCE_KEPT"


def a_probe_s_finding_now_answered(root: str | Path, broken: list[str], after: Any, description: str, *,
                                   product_runs: bool) -> bool:
    """Whether a fix that broke only unit tests stays because the harness's probe that raised its defect, asked again of
    the fixed product, no longer finds it (`interface_contract.still_raised`). Never raises.

    Measured on a notes service (9 of 9 hidden tests, "not deliverable"): the edge probe found a list sent as a text
    field taken with 201 and stored as ""; two fixes made the product refuse it, and each was reverted for one unit test
    that pinned the very answer the fix replaced ("a non-string body field stores an empty text and answers 201"); the
    release then blocked on the same finding. Across the week 29 of 133 fixes of probe findings were reverted for the
    product's own unit tests. A probe holds the product to its contract and the brief; a unit test the workers wrote that
    pins the replaced answer is raised to be brought up to date, as for a locked test a fix made pass. Always on: a bug
    fix (owner, 2026-11-05).
    """
    try:
        if not broken or not product_runs or not getattr(after, "unit_ran", False):
            return False
        if not all(str(item).startswith(_UNIT) for item in broken):
            return False  # a locked test, the build or the install: judged as before
        from app.acceptance import interface_contract

        return interface_contract.still_raised(root, str(description or "")) is False
    except Exception:  # noqa: BLE001 - judged as before
        logger.debug("Could not ask the probe again whether the fix answered its finding", exc_info=True)
        return False


#: What a fix kept because the probe that raised its defect no longer finds it made pass, in place of locked tests.
PROBE_FINDING_ANSWERED = "PROBE_FINDING_ANSWERED"


def note(root: str | Path, broken: list[str], locked: list[str], gone: list[str]) -> None:
    """Keep what a kept fix broke for `raised`, which the node holding the state calls. `locked` is the locked tests
    it made pass, `[WRITES_AT_ONCE_KEPT]` for one kept because writes made at once are now kept, or
    `[PROBE_FINDING_ANSWERED]` for one kept because the probe that raised its defect no longer finds it. Never raises."""
    path = Path(root) / STORE
    try:
        found = _read(path)
        for name in broken:
            found[name] = {"locked": locked[:MOST_LOCKED_NAMED], "gone": name in gone}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    except OSError:
        logger.warning("Could not note the unit tests a kept fix broke; the next round finds them failing", exc_info=True)


def _read(path: Path) -> dict[str, Any]:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def what_it_says(locked: list[str], gone: bool) -> str:
    """The defect's actual behaviour: which locked test it disagrees with, and what to do about it."""
    if locked == [WRITES_AT_ONCE_KEPT]:
        return (
            ("No test of that name ran" if gone else "It fails")
            + " since a fix that made the product keep every write sent at the same moment, as the harness's own check "
            "measured it (it lost such writes before). The fix was kept: losing writes loses the user's data. Where the "
            "unit test pins how the product did it before - an exact call and its arguments, a lock, one shared "
            "connection - change what it asserts to what the product now does, keep the test's name, and say in your "
            "answer that it was out of date. If it asserts something the criteria ask for, repair the product so both "
            "hold, and keep every write sent at the same moment: a change that loses them again is not a fix."
        )
    if locked == [PROBE_FINDING_ANSWERED]:
        return (
            ("No test of that name ran" if gone else "It fails")
            + " since a fix that answered a finding of the harness's own check of the product's interface (the check, "
            "asked again of the fixed product, no longer finds it). The fix was kept: the check holds the product to its "
            "contract and the brief. Where the unit test pins the answer the fix replaced - a value accepted, stored or "
            "converted that the check found should be refused, a status or a message from before - change what it "
            "asserts to what the product now does, keep the test's name, and say in your answer that it was out of date. "
            "If it asserts something the brief itself states, repair the product so both hold; a change that brings the "
            "check's finding back is not a fix."
        )
    named = ", ".join(f"`{name}`" for name in locked)
    return (
        ("No test of that name ran" if gone else "It fails")
        + f" since a fix that made the locked acceptance test(s) {named} pass. The unit test disagrees with the locked "
        "test. The fix was kept: the locked suite is the definition of done and no fix may change it. Where the two ask "
        "for opposite things, change what the unit test asserts to what the product now does, keep the test's name, and "
        "say in your answer that it was out of date. If it asserts something the locked test does not ask for, the fix "
        "damaged the product: repair the product so both pass. A change that fails the locked test is reverted."
    )


def raised(state: Any) -> list[Any]:
    """The defects for what kept fixes broke since the last call, for the next round; each is raised once."""
    from app.agents.specialists import ReportedDefect
    from app.graph.engineering import _owner_of, raised_by

    path = Path(state["repository"].root_path) / STORE
    found = _read(path)
    if not found:
        return []
    path.unlink(missing_ok=True)
    return raised_by("regression", [
        ReportedDefect(
            description=f"Regression: `{name}` passed before a fix was kept, and fails now.",
            severity="major",
            reproduction_steps="Run the unit tests in the project directory.",
            expected_behavior=("It passes, and writes sent at the same moment are each kept."
                               if list(item.get("locked") or []) == [WRITES_AT_ONCE_KEPT]
                               else "It passes, and the harness's check of the interface still finds nothing."
                               if list(item.get("locked") or []) == [PROBE_FINDING_ANSWERED]
                               else "It passes, and so does the locked acceptance test it disagrees with."),
            actual_behavior=what_it_says(list(item.get("locked") or []), bool(item.get("gone"))),
            affected_files=[],
            owner=_owner_of(state, ""),
        )
        for name, item in list(found.items())[:MOST_DEFECTS]
    ])


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch("UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE", BUILT)
