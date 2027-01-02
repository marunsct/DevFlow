"""A product that does not start keeps its own defect beside failing unit tests that fail for another reason.

Measured on one run: every request to the product failed for a reason in its entry file, and its unit tests failed for
another in its store. One test's name held the word "start", so the start failure was merged into "the unit tests
fail", its output was dropped, and two rounds of fixes and a new plan never saw why nothing was answered.
"""

from __future__ import annotations

from app.graph import start_first, workflow
from app.sprint import cause
from workflow_nodes import reported

STARTS_NOT = "The product does not start for the acceptance suite, so no test can reach it."
WHY_IT_STARTS_NOT = "TypeError: Adapter.__call__() takes 3 positional arguments but 4 were given"


def _unit_tests():
    return reported(
        "The unit tests fail. It says: Distinct causes, most failing first: - 36 failing, e.g. "
        "`pytest › test_post_returns_the_note`: assert '500 Internal Server Error' == 201 - 2 failing, e.g. "
        "`pytest › test_start_sh_logs_the_bound_address`: unable to open database file",
    )


def _start():
    return reported(STARTS_NOT, kind=cause.START_FAILURE, actual_behavior=WHY_IT_STARTS_NOT)


def _merged(found):
    """The round's own merging rules, in its order."""
    found = workflow._one_defect_per_root_error(workflow._one_defect_per_cause(found))
    return start_first.folded(workflow._one_defect_per_failing_tests(found, {}))


def test_the_start_failure_keeps_its_own_defect_and_output():
    found = _merged([_unit_tests(), _start()])
    starts = [item for item in found if item.description == STARTS_NOT]
    assert len(found) == 2 and len(starts) == 1
    assert WHY_IT_STARTS_NOT in starts[0].actual_behavior


def test_it_is_told_apart_whichever_is_reported_first():
    found = _merged([_start(), _unit_tests()])
    assert [item.description[:20] for item in found] == [STARTS_NOT[:20], "The unit tests fail."]
