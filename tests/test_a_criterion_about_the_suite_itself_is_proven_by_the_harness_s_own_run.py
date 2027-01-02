"""A criterion about the test suite itself is proven by the harness's own run of the suite, not by a test inside it.

Measured on a command-line run: "The test suite runs headlessly and reports pass/fail by itself" was tested by starting
the project's two test commands from inside the locked suite. The test failed whenever another did, and a product that
passed every hidden test took 15 rounds and shipped not deliverable on that criterion alone.
"""
from __future__ import annotations

import re

import pytest

from app.acceptance import contract_coverage, requests, suite
from the_acceptance_review import a_service_suite, measured, recorded_checks, reviewed

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
ABOUT = "The test suite runs headlessly and reports pass/fail by itself, with nothing else running"
OF_THE_PRODUCT = "`hours <file>` prints one line for each client"
FAIR = "import test from 'node:test';\ntest('[AC-1] prints a line for each client', () => {});\n"
STARTS_ITSELF = (FAIR + "test('[AC-2] the suite reports by itself', () => {\n"
                 "  const ran = spawnSync('npm', ['run', 'test:acceptance'], { cwd: dir });\n"
                 "  assert.equal(ran.status, 0);\n});\n")
LISTED = ("api.spec.js › [AC-1] prints a line for each client", "failed", "AssertionError")


def _a_suite(tmp_path, text=FAIR, about=ABOUT):
    from app.acceptance.criteria import Criterion

    root = a_service_suite(tmp_path, text)
    suite.save_criteria(root, [Criterion("AC-1", OF_THE_PRODUCT, "brief"), Criterion("AC-2", about, "intake")])
    return root


def test_it_has_no_gap_and_the_run_of_the_suite_proves_it_while_another_test_fails(tmp_path):
    root = _a_suite(tmp_path)

    judged = suite._judged(root, measured(LISTED, ("api.spec.js › opens", "passed")), save=False)

    assert suite.gaps(root) == []
    assert judged.criteria["AC-1"].status == "failed"
    assert judged.criteria["AC-2"].status == "passed"
    assert "1 passed, 1 failed" in judged.criteria["AC-2"].tests[0]["message"]


def test_a_run_that_reported_nothing_proves_nothing(tmp_path):
    judged = suite._judged(_a_suite(tmp_path), measured(), save=False)

    assert judged.criteria["AC-2"].status == "untested"


def test_a_failing_test_of_it_that_starts_the_suite_again_is_not_its_measure(tmp_path):
    root = _a_suite(tmp_path, STARTS_ITSELF)

    judged = suite._judged(root, measured(LISTED, ("api.spec.js › [AC-2] the suite reports by itself", "failed", "1 !== 0")),
                           save=False)

    assert judged.criteria["AC-2"].status == "passed"


def test_a_failing_test_of_it_that_checks_something_else_is(tmp_path):
    root = _a_suite(tmp_path, FAIR + "test('[AC-2] names each test in its report', () => { assert.ok(false); });\n")

    judged = suite._judged(root, measured(("api.spec.js › [AC-2] names each test in its report", "failed", "no")), save=False)

    assert judged.criteria["AC-2"].status == "failed"


@pytest.mark.parametrize("about", [
    "The page is usable at a phone width, verified by a headless browser check that reports pass or fail on its own",
    "The tool runs using only the standard library, and its checks report pass or fail without a human",
    "The whole suite runs with no third-party install and reports pass/fail by itself",
    "The report lists every check that failed",
])
def test_a_criterion_that_asks_something_of_the_product_still_needs_its_test(tmp_path, about):
    root = _a_suite(tmp_path, about=about)

    assert any("AC-2" in gap for gap in suite.gaps(root))
    assert suite._judged(root, measured(LISTED), save=False).criteria["AC-2"].status == "untested"


def test_a_test_that_starts_the_suite_goes_back_to_be_taken_out_once(tmp_path):
    root = _a_suite(tmp_path, STARTS_ITSELF)
    result = measured(LISTED, ("api.spec.js › [AC-2] the suite reports by itself", "failed", "1 !== 0"))

    first, _ = reviewed(root, result, rounds=1)
    again, _ = reviewed(root, result, rounds=2)

    sent = [line for line in first["acceptance_feedback"] if "Take this test out" in line]
    assert len(sent) == 1 and "[AC-2] the suite reports by itself" in sent[0]
    assert recorded_checks(root).count("tests_that_run_their_own_suite") == 1
    assert not any("Take this test out" in str(line) for line in again.get("acceptance_feedback") or [])
    assert not BANNED.search(sent[0])


def test_the_writers_and_the_reviewers_are_told_it_needs_no_test(tmp_path):
    product, about = requests.criteria_text(suite.criteria(_a_suite(tmp_path))).splitlines()

    assert "write no test for it" in about and "never start the suite" in about
    assert "write no test" not in product
    assert not BANNED.search(about)


def test_the_contract_s_line_that_runs_the_suite_asks_for_no_test_and_another_command_s_does(tmp_path):
    root = _a_suite(tmp_path)
    own = " ".join(suite._command(root)[0])

    missing = contract_coverage.lines_with_no_test(
        root, [f"AC-2 command {own} -> exit 0", "AC-1 command hours export log.txt -> exit 0"])

    assert missing and all("hours export" in line for line in missing)
