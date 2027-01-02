"""A locked test ruled wrong that stays locked is no reason to change the product, nor to put a fix back (LF.2470).

Past its cap a dispute's ruling leaves the test as it is, and its criterion is deferred (`suite.tests_ruled_wrong`).
Measured on one run: four minutes after such a ruling the same round went on to the defect raised before it, and the
fixer made the product drop records it is meant to count, because the test expected them gone. The code review found the
loss; its fix was put back for breaking the test that had been ruled wrong, and the product shipped with it.

So such a test is asked of nobody: a defect whose every failing locked test is ruled wrong goes to no product fixer and
gets no last try before release, and a fix that breaks only such tests has broken nothing. Every other locked test
keeps its full weight. Never raises.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Iterable

logger = logging.getLogger(__name__)

_LOCKED = "acceptance: "
#: In the ledger, for a defect left alone.
LEFT = "every locked test it fails was ruled wrong by the dispute and stays locked: the product is not changed to pass it"


def is_ruled_wrong(root: str | Path, name: Any, ruled: Iterable[str] | None = None, *,
                   test: dict[str, Any] | None = None) -> bool:
    """Whether the locked test measured as `name` was ruled wrong and stays locked. Where another file of the suite has a
    test of its title, only when the ruling was on this one's file (LF.2576); `test` is its entry in a measurement."""
    from app.acceptance import suite, which_file
    from app.acceptance.repair_outcome import its_own_name

    measured = str(name or "").removeprefix(_LOCKED)
    last = measured.rsplit(" › ", 1)[-1].rsplit("::", 1)[-1].strip()
    in_files = suite.files_ruled_wrong_in(root)
    for named in suite.tests_ruled_wrong(root) if ruled is None else ruled:
        title = str(named).rsplit(" › ", 1)[-1].rsplit("::", 1)[-1].strip()
        # A ruling on one case of a parametrized test is about that case; one on the test is about them all.
        if (last == title or (its_own_name(title) == title and its_own_name(last) == title)) and which_file.covers(
                root, in_files.get(str(named)), measured, test):
            return True
    return False


def still_counted(root: str | Path, broken: list[str]) -> list[str]:
    """`broken` (what a fix broke, as the fix guard names it) without the locked tests ruled wrong."""
    try:
        from app.acceptance import suite

        ruled = suite.tests_ruled_wrong(root)
        if not ruled:
            return broken
        kept = [item for item in broken if not (str(item).startswith(_LOCKED) and is_ruled_wrong(root, item, ruled))]
        if len(kept) < len(broken):
            logger.warning("Not counted against the fix, a dispute having ruled them wrong: %s",
                           "; ".join(item for item in broken if item not in kept))
        return kept
    except Exception:  # noqa: BLE001 - every test counts, as before
        logger.debug("Could not read the locked tests ruled wrong", exc_info=True)
        return broken


def only_such_tests_fail(root: str | Path, criteria: Iterable[str]) -> bool:
    """Whether `criteria` have failing locked tests in the last measurement and each of them was ruled wrong."""
    try:
        from app.acceptance import suite

        ruled = suite.tests_ruled_wrong(root)
        entries = (suite.last_result(root) or {}).get("criteria") or {}
        failing = [test for criterion in criteria
                   for test in (entries.get(criterion) or {}).get("tests") or [] if test.get("outcome") == "failed"]
        return bool(ruled and failing) and all(
            is_ruled_wrong(root, test.get("name"), ruled, test=test) for test in failing)
    except Exception:  # noqa: BLE001 - the fixer is sent, as before
        logger.debug("Could not read whether a defect's tests were ruled wrong", exc_info=True)
        return False


def proven_but_for_them(root: str | Path, criterion: str) -> tuple[list[str], int]:
    """(the failing locked tests of a deferred criterion, how many of its tests pass) when each failing one was ruled
    wrong and at least one other passes in the last measurement; ([], 0) otherwise (LF.2585).

    Measured on four delivered products: a dispute ruled one case of a test wrong, 17 to 34 others of the same
    criterion passed, and the release called the criterion cut. One with no passing test is still unproven."""
    from app.acceptance import suite

    if not only_such_tests_fail(root, [criterion]):
        return [], 0
    entry = ((suite.last_result(root) or {}).get("criteria") or {}).get(criterion) or {}
    outcomes = [(str(test.get("name") or ""), test.get("outcome")) for test in entry.get("tests") or []]
    passing = sum(1 for _, outcome in outcomes if outcome == "passed")
    return ([name for name, outcome in outcomes if outcome == "failed"], passing) if passing else ([], 0)


def _only_from_the_suite(defect: Any) -> bool:
    """Whether the locked suite's failing criteria alone raised `defect`. A review's finding on the same criterion, or a
    probe's merged with it, is about the product: measured, the review found what the fix for the wrong test had lost."""
    from app.graph.fresh_evidence import _A_CRITERION_S_DEFECT
    from app.graph.rewritten_fixes import _WITH_A_FAILING_CRITERION
    from app.graph.workflow import SAME_PROBLEM_ELSEWHERE

    own, _, merged = str(getattr(defect, "description", "") or "").partition(SAME_PROBLEM_ELSEWHERE)
    raised = _A_CRITERION_S_DEFECT.match(own)
    others = [line for line in merged.splitlines() if line.strip()]
    return bool(raised) and not own[raised.end():].strip() and all(map(_WITH_A_FAILING_CRITERION.match, others))


def left_alone(state: Any, cycle: Any, index: int, stage: str) -> bool:
    """Whether defect `index` is passed over, in the ledger with why: the locked suite alone raised it, and each test
    its criteria fail was ruled wrong. Measured: the ruling came in the middle of a round, and only a new round sets such defects aside."""
    try:
        from app.acceptance.junit import tags_in
        from app.observability import defect_ledger

        defect = cycle.defects[index]
        text = " ".join(str(getattr(defect, field, "") or "") for field in ("description", "actual_behavior"))
        criteria = [tag for tag in tags_in(text) if tag.startswith("AC-")]
        if (not criteria or state.get("pending_inner_thread_id") or not _only_from_the_suite(defect)
                or not only_such_tests_fail(state["repository"].root_path, criteria)):
            return False
        defect_ledger.note("left open", stage, defect=defect, round_=state.get("test_round", 0), index=index,
                           sprint=state.get("current_sprint_index", 0), detail=LEFT)
        logger.warning("Defect '%s' goes to no fixer: %s", str(defect.description)[:80], LEFT)
        return True
    except Exception:  # noqa: BLE001 - the fixer is sent, as before
        logger.debug("Could not leave a defect alone", exc_info=True)
        return False


__all__ = ["LEFT", "is_ruled_wrong", "left_alone", "only_such_tests_fail", "proven_but_for_them",
           "still_counted"]
