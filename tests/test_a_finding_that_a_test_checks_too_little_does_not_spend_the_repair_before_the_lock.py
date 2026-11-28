"""A finding graded blocking that says only that a test checks too little does not spend the repair before the lock
(LF.1712).

Measured on a full-stack run: at the review's limit, with its one strengthening already spent, the QA lead graded
blocking a finding that the start test "never checks that start.sh exists ... doesn't verify that PORT or DATA_DIR
environment variables are used" - a test too weak, which its own severity rule calls major. The one repair before the
lock (LF.1442) is for tests that fail on a correct product, and it went to this finding with the words "change nothing
any test checks". The writer made the test read start.sh for 'PORT' and 'DATA_DIR'. The next review called that test
one that "will always fail regardless of whether the product meets AC-14". The repair was spent, so the suite locked
with that finding open. Over 34 stored runs, 16 of the 18 findings the QA lead graded blocking said a test cannot pass.
Two said only that a test is too weak, and this is one of them. The finding texts are the QA lead's real answers.
"""
from __future__ import annotations

from app.graph import suite_gate
from app.graph.acceptance_nodes import REPAIR_ONLY

TOO_WEAK = (
    "AC-14: The test [AC-14] Service starts on 127.0.0.1 at PORT with DATA_DIR never checks that start.sh exists in "
    "the project directory, never executes it, and doesn't verify that PORT or DATA_DIR environment variables are "
    "used. It only navigates to the page (which the harness already started via playwright.config.js webServer "
    "config) and creates a bookmark. A product could pass this test without having a working start.sh, without "
    "binding to the PORT env var, and without using DATA_DIR for persistence."
)

CANNOT_PASS = (
    "AC-2: The test '[AC-2][AC-7] GET /notes returns all notes as an array' asserts notes.length === 2, but it runs "
    "after AC-1 which creates a note that is never deleted. A correct product would have 3 notes in the database "
    "(AC-1's + AC-2's two), so the test would fail with length 3 instead of 2. No correct product can pass this test "
    "as written."
)

#: Too weak and unpassable in one finding: the words that a correct product fails keep it a repair.
BOTH = (
    "AC-12 (invalid JSON test): The test at api.spec.js:159 does not verify the error message, and it asserts "
    "`expect(list).toEqual([])`, requiring the entire bookmark list to be empty, so any prior test that left data "
    "makes it fail regardless of whether the product correctly handled the invalid JSON."
)


def test_a_blocking_finding_that_a_test_checks_too_little_is_not_repaired_before_the_lock(tmp_path):
    assert suite_gate.repair_before_the_lock(tmp_path, [TOO_WEAK], {TOO_WEAK: "blocking"}) == []


def test_the_repair_it_did_not_spend_is_still_there_for_a_test_that_cannot_pass(tmp_path):
    suite_gate.repair_before_the_lock(tmp_path, [TOO_WEAK], {TOO_WEAK: "blocking"})

    feedback = suite_gate.repair_before_the_lock(tmp_path, [CANNOT_PASS], {CANNOT_PASS: "blocking"})

    assert feedback == [REPAIR_ONLY, CANNOT_PASS]


def test_beside_it_only_the_tests_that_cannot_pass_are_sent_for_the_repair(tmp_path):
    graded = {TOO_WEAK: "blocking", CANNOT_PASS: "blocking", BOTH: "blocking"}

    feedback = suite_gate.repair_before_the_lock(tmp_path, [TOO_WEAK, CANNOT_PASS, BOTH], graded)

    assert feedback == [REPAIR_ONLY, CANNOT_PASS, BOTH]
