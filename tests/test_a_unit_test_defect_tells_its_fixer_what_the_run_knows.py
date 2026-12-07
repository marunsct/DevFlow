"""The defect raised for failing unit tests tells its fixer what the run knows of them.

Measured on several runs:

- the report's messages opened with the frame (`self = <...>`), the first 600 characters never reached the error, and
  the defect held only the last cause's cut-off lines; two fix rounds changed one assertion each;
- 521 of 625 fixer requests carried the last failing command - maybe another defect's - and only 61 the defect's own
  failing tests;
- unit tests that shipped failing beside a locked suite passing in full asserted a key order, a count other tests'
  data changed, and a body the interface does not give; fixers changed the product for them and were reverted;
- the unit tests called the product's factory as it was before a fix made it asynchronous; two fixes changed the
  product to suit them, broke passing acceptance tests and were reverted.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app import ci
from app.acceptance import suite
from app.agents.specialists import ReportedDefect
from app.graph import workflow
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


# --- each cause, by its error line ----------------------------------------------------------------------------------

FRAME = "self = <tests.test_store.TestRecords object at 0x7f>\ndata_dir = '/tmp/x'\n\n" + "    def body(self):\n" * 40


def _failed(name, error, within="tests.test_store.TestRecords"):
    return SimpleNamespace(outcome="failed", name=name, within=within, file="",
                           message=FRAME + f">       store.add('a')\n\nE           {error}\n\nstore.py:53: {error.split(':')[0]}")


TESTS = [_failed(f"test_{n}", "sqlite3.OperationalError: no such table: records") for n in range(18)] + [
    _failed("test_signin", "TypeError: 'dict' object is not callable", within="tests.test_auth.TestFlow"),
    _failed("test_signin_wrong", "TypeError: 'dict' object is not callable", within="tests.test_auth.TestFlow"),
    SimpleNamespace(outcome="passed", name="test_ok", within="", file="", message=""),
]


def test_each_failure_is_shown_by_its_error_line():
    said = ci.what_the_failing_unit_tests_say(TESTS)
    listed = said.split(ci.DISTINCT_CAUSES)[0]
    assert "self = <" not in listed and listed.count("no such table: records") == 12
    # The first twelve listed share one cause; the other is named only because the causes are grouped.
    assert "'dict' object is not callable" not in listed and "'dict' object is not callable" in said


def test_the_causes_are_grouped_most_failing_first():
    causes = ci.the_distinct_causes("runner output\n" + ci.what_the_failing_unit_tests_say(TESTS))
    lines = causes.splitlines()
    assert lines[0] == ci.DISTINCT_CAUSES
    assert lines[1].startswith("- 18 failing") and lines[1].endswith("sqlite3.OperationalError: no such table: records")
    assert lines[2].startswith("- 2 failing") and "tests.test_auth.TestFlow › test_signin" in lines[2]


def test_the_defect_says_every_cause():
    output = "....FF\n" + "FAILED tests/test_store.py::x - sqli...\n" * 8 + ci.what_the_failing_unit_tests_say(TESTS)
    defect = workflow._the_unit_tests_fail(SimpleNamespace(delegated_tasks=[]), output)
    stated = defect.description.split("The runner's output ends:")[0]
    assert "no such table: records" in stated and "'dict' object is not callable" in stated


def test_one_failure_or_a_short_message_is_as_before():
    one = [SimpleNamespace(outcome="failed", name="t", within="", file="a.test.js", message="expected 2 to be 3")]
    assert ci.what_the_failing_unit_tests_say(one) == (
        "Failing tests, from the runner's report:\n- t (a.test.js): expected 2 to be 3")
    assert ci.the_distinct_causes("nothing grouped here") == ""


def test_its_words_ban_the_product_s_nouns():
    assert not BANNED.search(ci.DISTINCT_CAUSES + " failing, e.g.")


# --- the fixer sees its own failing tests ---------------------------------------------------------------------------

REPORT = """<testsuites><testsuite name="unit">
<testcase classname="tests.test_store" name="test_create_stores_in_store"><failure message="assert 0 == 1">assert len(bookmarks) == 1
E   assert 0 == 1</failure></testcase>
<testcase classname="tests.test_routes" name="test_get_root_returns_200"><failure message="assert 404 == 200">assert 404 == 200</failure></testcase>
<testcase classname="tests.test_routes" name="test_passes"/>
</testsuite></testsuites>"""


def _root(tmp_path):
    contract.write(tmp_path, pack_named("python-http-api"), "notes-api", "Notes")
    (tmp_path / "notes-api" / "test-results").mkdir(parents=True)
    (tmp_path / "notes-api" / "test-results" / "unit.xml").write_text(REPORT)
    return tmp_path


def test_the_tests_the_defect_names_are_shown(tmp_path):
    shown = suite.what_the_unit_tests_printed(_root(tmp_path), "The unit tests fail. It says: pytest › test_create_stores_in_store: assert 0 == 1")
    assert shown["title"] == "What its failing tests printed"
    assert "test_create_stores_in_store" in shown["output"] and "assert len(bookmarks) == 1" in shown["output"]
    assert "test_get_root_returns_200" not in shown["output"]


def test_every_failing_test_when_it_names_none(tmp_path):
    shown = suite.what_the_unit_tests_printed(_root(tmp_path), "The unit tests fail.")
    assert "test_create_stores_in_store" in shown["output"] and "test_get_root_returns_200" in shown["output"]


def test_another_defect_gets_nothing_from_it(tmp_path):
    assert suite.what_the_unit_tests_printed(_root(tmp_path), "[AC-3] Delete a note - the acceptance suite says ...") is None


def test_the_fix_request_uses_it_before_the_last_command(tmp_path):
    """The fixer - the agent loop's request, and the rewrite in fast delivery - is shown a failing criterion's own
    tests first, then the failing unit tests', and the last failing command only when neither has anything."""
    import the_fix_stage

    from app.agents.specialists import SpecialistOutput

    criteria, unit, last = ({"title": which, "output": which} for which in ("criteria", "unit", "last"))

    def shown(printed: dict) -> tuple:
        _, loop = the_fix_stage.run(tmp_path, the_fix_stage.a_state(tmp_path), printed=printed)
        _, rewrite = the_fix_stage.run(tmp_path, the_fix_stage.a_state(tmp_path), printed=printed, fast=True,
                                          rewrite=SpecialistOutput(changed_files=["app/count.js"]))
        return loop.request_args[0][8], rewrite.rewrites[0]["last_failure"]

    assert shown({"criteria": criteria, "unit": unit, "last": last}) == (criteria, criteria)
    assert shown({"unit": unit, "last": last}) == (unit, unit)
    assert shown({"last": last}) == (last, last)


# --- beside a green locked suite, the unit test may be the one that is wrong ----------------------------------------

def test_beside_a_green_suite_the_defect_says_the_unit_test_may_be_wrong():
    defect = workflow._the_unit_tests_fail(None, "1 failing", beside_a_green_suite=True)
    assert workflow.BESIDE_A_GREEN_SUITE in defect.actual_behavior
    assert defect.description.startswith(workflow.UNIT_TESTS_FAIL)
    assert not BANNED.search(workflow.BESIDE_A_GREEN_SUITE)
    assert workflow.BESIDE_A_GREEN_SUITE not in workflow._the_unit_tests_fail(None, "1 failing").actual_behavior


@pytest.mark.parametrize("failing_due, failed, beside", [
    ([], 0, True),
    (["AC-2"], 1, False),
    ([], 2, False),  # a failure the round does not count as due: the suite is not green
])
def test_the_harness_round_says_it_when_nothing_due_fails(tmp_path, monkeypatch, failing_due, failed, beside):
    from workflow_node_stubs import run_a_test_round

    seen = run_a_test_round(monkeypatch, tmp_path, failing_due=failing_due, saved_run={"ran": True, "failed": failed},
                            overrides={"app.delivery.fast": lambda: True,
                                       "app.graph.workflow._run_unit_tests_procedurally": lambda root: (False, "1 failing")})

    unit = [d for d in seen.update["remediation"].defects if d.description.startswith(workflow.UNIT_TESTS_FAIL)]
    assert len(unit) == 1
    assert (workflow.BESIDE_A_GREEN_SUITE in unit[0].actual_behavior) is beside


# --- a unit test fix that broke the locked suite: the unit tests are out of date ------------------------------------

class _Cycle:
    def __init__(self, defects):
        self.defects = defects

    def model_copy(self, update):
        return _Cycle(update["defects"])


def _reverted(description: str, broke: str) -> str:
    defect = ReportedDefect(description=description, severity="major", reproduction_steps="r",
                            expected_behavior="e", actual_behavior="a", affected_files=[], owner="backend")
    return workflow._noted_as_reverted(_Cycle([defect]), [0], [broke]).defects[0].actual_behavior


def test_a_unit_test_defect_that_broke_acceptance_tests_is_told_to_change_the_unit_tests():
    said = _reverted(workflow.UNIT_TESTS_FAIL + " It says: undefined !== 201",
                     "acceptance: notes.spec.js › [AC-1] creates a note")
    assert "the unit tests are out of date" in said and "leave the product as it is" in said
    assert not BANNED.search(workflow.UNIT_TESTS_AGAINST_THE_SUITE)


@pytest.mark.parametrize("description, broke", [
    ("[AC-1] Create a note - the acceptance suite says this does not work yet.", "acceptance: notes.spec.js › [AC-2] lists"),
    (workflow.UNIT_TESTS_FAIL, "unit: app.test.ts › creates"),
], ids=["a-product-defect", "a-unit-only-break"])
def test_a_product_defect_or_a_unit_only_break_is_not_told_so(description, broke):
    assert "unit tests are out of date" not in _reverted(description, broke)
