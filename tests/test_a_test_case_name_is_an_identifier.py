"""A test name the specification gives in a test case is one every language can write as an identifier.

One specification named a case `test_AC-2_json_mode_...` - a criterion id, hyphen and all, inside a test function's
name. The name was pinned into the testing work order as written, the model wrote `def test_AC-2_...`, and the
write guard refused the unparseable file again and again. The criterion's own label, paths, file names and quoted
titles stay as written, and the criterion is still read from the name.
"""

from __future__ import annotations

from app.acceptance.junit import tags_in
from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.technical_lead import SpecialistTask
from app.graph.planned_work import work_orders_from_the_specification

_CASE = (
    "AC-2 - `test_AC-2_json_mode_prints_one_line` (acceptance, in `app-x/acceptance/`). Setup: the fixture "
    "`app-x/tests/fixtures/basic.txt`; helpers in `tests/test-helpers.js`; title \"test_AC-2 stays quoted\"; "
    "a test-driven check. Go: `TestAC-3Totals`."
)


def test_the_specification_s_test_names_are_identifiers() -> None:
    spec = TechnicalSpecificationOutput(test_cases=[_CASE])

    case = spec.test_cases[0]
    assert "`test_AC_2_json_mode_prints_one_line`" in case
    assert "`TestAC_3Totals`" in case
    # Everything else as written: the label, paths, a file name, a quoted title, a hyphenated word.
    assert case.startswith("AC-2 - ")
    assert "`app-x/acceptance/`" in case and "`app-x/tests/fixtures/basic.txt`" in case
    assert "`tests/test-helpers.js`" in case
    assert "\"test_AC-2 stays quoted\"" in case
    assert "test-driven" in case
    # The criterion is still read from the name.
    assert tags_in("test_AC_2_json_mode_prints_one_line") == ("AC-2",)


def test_a_work_order_s_test_names_are_identifiers() -> None:
    task = SpecialistTask(specialist_role="testing", title="Tests", task_description="Write the tests.",
                          test_cases=["`test_CR-12_exports_csv` proves CR-12"])

    assert task.test_cases == ["`test_CR_12_exports_csv` proves CR-12"]


def test_the_names_pinned_into_the_harness_s_work_orders_are_identifiers() -> None:
    # A specification revived without validation still pins identifiers.
    spec = TechnicalSpecificationOutput.model_construct(
        file_plan=["`app-x/tool.py` - the tool.", "`app-x/tests/test_tool.py` - its tests."],
        test_cases=["AC-2 - `test_AC-2_json_mode` in `app-x/tests/test_tool.py`."],
    )

    plan = work_orders_from_the_specification(spec, "goal", ["AC-2 json mode"], [])

    testing = next(task for task in plan.delegated_tasks if task.specialist_role == "testing")
    assert testing.test_cases == ["AC-2 - `test_AC_2_json_mode` in `app-x/tests/test_tool.py`."]
