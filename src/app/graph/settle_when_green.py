"""A sprint whose acceptance suite is fully green is not planned again for the unit tests alone (behind `SETTLE_WHEN_ACCEPTANCE_IS_GREEN`).

Measured on a small-model run: all 18 acceptance criteria passed from the eighteenth minute, the one open defect was
a unit test the model had written (tests sharing a temporary folder), and the sprint was planned again, drafted again
and measured again, each pass ending the same way. The acceptance suite is the run's definition of done; a unit
test that fails beside a fully green suite is a known issue the release records (`release_with_failing_unit_tests`),
not a reason to redraft a product that works.

The rule applies from the first exhaustion on (owner 2026-10-27: the one re-plan it used to wait for redrafted a
product whose 12 acceptance tests all passed, and the escalation then accepted it as it was), only when the suite ran,
every acceptance test passed and every defect still open is a failing unit test. It sends the sprint where the re-plan
limit does: to the escalation, which decides to accept it with the open problems recorded.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.observability.degraded import degraded
from app.switches import BUILT, declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file turns it on.
ON_BY_DEFAULT = False

#: A re-plan has already been tried this many times.
AFTER_REPLANS = 0

#: How a defect from a failing unit-test run begins (`workflow.UNIT_TESTS_FAIL`).
UNIT_TESTS_FAIL = "The unit tests fail."

#: Defects a check read from the files rather than from a test that failed. Measured on one run: every acceptance test
#: and every unit test passed, and the sprint was planned again for a cross-file finding about scratch files a dead
#: attempt left in the unit-test folder. Beside a green suite it is a known issue the release records.
READ_FROM_THE_FILES = ("cross-file check",)


def enabled() -> bool:
    return is_on("SETTLE_WHEN_ACCEPTANCE_IS_GREEN", ON_BY_DEFAULT)


def _a_unit_test_failure(defect: Any, acceptance_command: str) -> bool:
    """Whether an open defect is a failing unit test: the harness's own wording, or a test round's defect in its words.

    A test round's model words the defect itself ("the error handler answers with a body where the test expects
    none"), so the opening words alone missed it: measured on a small-model run, 18 of 18 criteria passed for three
    rounds and the sprint was planned again twice for two such defects. Such a defect carries the test command the
    round left failing (`caught_by`); beside a green suite that is not the suite, and it names no criterion.

    Never one that carries a harness probe's finding, even merged under failing unit tests: what a probe finds blocks
    the release (`probes_at_release.carries_a_finding`).
    """
    from app.acceptance import probes_at_release

    if probes_at_release.carries_a_finding(defect):
        return False
    if str(getattr(defect, "description", "") or "").startswith(UNIT_TESTS_FAIL):
        return True
    caught_by = str(getattr(defect, "caught_by", "") or "").strip()
    return bool(caught_by) and caught_by != acceptance_command and not list(getattr(defect, "failing_criteria", None) or [])


def the_locked_suite_is_green(root: str | Path) -> bool:
    """Whether the harness's last run of the locked acceptance suite ran, passed tests and failed none. Never raises."""
    try:
        from app.acceptance import suite

        result = suite.last_result(root) or {}
        return (bool(result.get("ran")) and int(result.get("passed") or 0) > 0 and int(result.get("failed") or 0) == 0
                and not str(result.get("problem") or ""))
    except Exception:  # noqa: BLE001 - a rule that cannot tell says it is not green
        return False


def the_locked_suite_is_green_for_this_sprint(root: str | Path) -> bool:
    """Whether the locked suite's last run failed only tests that wait on a later sprint's criteria. Never raises.

    Measured on one run: sprint 1 of 2 had 18 locked tests failing, every one a test of a criterion not yet due; the
    milestone review accepted it, the measured-suite gate sent it back, the lead re-planned with nothing to build, and
    the run went round review, re-plan and review three times without building anything.
    """
    try:
        from app.acceptance import junit, sprint_scope, suite

        result = suite.last_result(root) or {}
        if not (result.get("ran") and int(result.get("passed") or 0) > 0 and not str(result.get("problem") or "")):
            return False
        waiting = sprint_scope.waiting_tests(root)
        command = suite._command(root)  # noqa: SLF001 - the suite's own report
        if not waiting or not command:
            return False
        report = junit.read(Path(root) / command[2] / command[1])
        failing = [t.name for t in report.tests if t.outcome == "failed"]
        return bool(failing) and all(sprint_scope.waits_on(name, waiting) for name in failing)
    except Exception:  # noqa: BLE001 - a rule that cannot tell says it is not green
        return False


def the_acceptance_command(root: str | Path) -> str:
    """The locked suite's own command, as the execution ledger records commands; "" when unknown. Never raises."""
    try:
        from app.acceptance import suite

        command = suite._command(root)  # noqa: SLF001 - the suite's own command
        return " ".join(command[0]) if command else ""
    except Exception:  # noqa: BLE001
        return ""


def applies(root: str | Path, defects: Any, replans: int) -> bool:
    """Whether the sprint should go to the escalation now: the acceptance suite is green and only unit tests, or findings read from the files, are open."""
    if not enabled() or replans < AFTER_REPLANS:
        return False
    try:
        from app.acceptance import suite

        result = suite.last_result(root) or {}
        if not result.get("ran") or int(result.get("passed") or 0) <= 0:
            return False
        # Green for this sprint is enough (LR.26): found in a code review, failing tests that wait on later sprints'
        # criteria kept sprint 1 of a multi-sprint run from ever settling.
        if int(result.get("failed") or 0) > 0 and not the_locked_suite_is_green_for_this_sprint(root):
            return False
        if str(result.get("problem") or ""):
            return False
        still_open = [d for d in defects or () if getattr(d, "status", "") == "open"]
        command = suite._command(root)
        acceptance = " ".join(command[0]) if command else ""
        return bool(still_open) and all(
            _a_unit_test_failure(d, acceptance) or str(getattr(d, "source", "") or "") in READ_FROM_THE_FILES
            for d in still_open
        )
    except Exception as error:  # noqa: BLE001 - a rule that cannot tell leaves the sprint as it was
        degraded("settle_when_green", error)
        return False


def open_after_the_put_back(root: str | Path, defects: Any) -> list[Any]:
    """`defects` without those about criteria that all pass in the suite's last run: what is still open once the best
    attempt is back. A defect naming no criterion stays. Never raises.

    Measured on one run: a kept fix broke one acceptance test, the sprint ran out at 28 of 29, the best attempt (29 of
    29, only unit tests failing) was put back after the decision to plan again, and the green sprint was planned again.
    """
    try:
        from app.acceptance import suite
        from app.acceptance.junit import tags_in

        criteria = {**((suite.last_result(root) or {}).get("criteria") or {})}
        kept = []
        for defect in defects or ():
            named = [tag for tag in tags_in(str(getattr(defect, "description", "") or "")) if tag in criteria]
            passing = named and all((criteria[tag] or {}).get("status") == "passed" for tag in named)
            if getattr(defect, "status", "") == "open" and passing:
                defect = defect.model_copy(update={"status": "fixed"}) if hasattr(defect, "model_copy") else defect
            kept.append(defect)
        return kept
    except Exception:  # noqa: BLE001 - the defects as they were
        return list(defects or ())


__all__ = ["AFTER_REPLANS", "ON_BY_DEFAULT", "READ_FROM_THE_FILES", "applies", "enabled", "the_acceptance_command",
           "the_locked_suite_is_green", "open_after_the_put_back"]


declare_switch("SETTLE_WHEN_ACCEPTANCE_IS_GREEN", BUILT)
