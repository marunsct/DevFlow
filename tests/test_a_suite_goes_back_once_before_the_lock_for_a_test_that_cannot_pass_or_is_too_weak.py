"""At the review's round limit, a test that can never pass or is too weak goes back once more instead of being locked.

- Cannot pass: at the limit, one run's suite locked with tests asking the whole page for "Done", "Edit" and "Delete"
  while the brief gives one to each record; found again only after a build and a test round.
- Too weak: over 21 release-candidate runs the review left 30 problems open at the lock; 13 said a test only checked a
  status or never verified what the product returns, and one shipped a false acceptance. Another run's suite, past the
  limit after five passes that could not run, locked with a control found by no name; a hidden test failed on it.
- Fails a correct product (LF.1442): a suite locked with the QA lead's blocking finding that the tag filter test
  leaves a record behind, so the invalid JSON test fails on a correct product; fix rounds ran against it for 88
  minutes before the harness's own check reopened the suite. The findings and severities are the QA lead's real answer.
Other findings keep the limit.
"""
import re

import pytest

from app.acceptance import suite
from app.graph import acceptance_nodes as nodes
from app.graph import suite_gate
from the_acceptance_review import A_FAIR_TEST, FAILED, NO_PRODUCT_CAN_PASS, PASSED, a_service_suite, measured, qa_lead, reviewed

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CANNOT = ['`todo/acceptance/a.spec.js` line(s) 85 ask the whole page for "Done", and the brief gives one to each record']
WEAK = "AC-10: test_ac10_get_note_not_found only asserts status code 404; it does not assert the response body."
NEVER = "AC-9: The test does not verify that GET /notes returns an empty array when no notes exist."
OTHER = "AC-15: start.sh should be named in the README as the way to start the service."
NAMED = ("`bookmarks/acceptance/e2e/ui.spec.ts` finds a control by something no person sees on line(s) 130 "
         "(`await page.locator('#filter-by-tag').fill(\"work\");`). Find each by the label the brief gives it.")
NO_NAME = 'The brief names these controls and no test finds any of them by that name: "Filter by tag".'


def test_at_the_limit_cannot_pass_findings_go_back_once():
    assert nodes.cannot_pass_to_lock(CANNOT, rounds=3, limit=3) == [nodes.REPAIR_ONLY, *CANNOT]
    assert nodes.cannot_pass_to_lock(CANNOT, rounds=4, limit=3) == [nodes.REPAIR_ONLY, *CANNOT], "past the limit, never reached by an exact comparison, still once"
    assert nodes.cannot_pass_to_lock(CANNOT, rounds=4, limit=3, already_sent=True) == []
    assert nodes.cannot_pass_to_lock(CANNOT, rounds=2, limit=3) == []
    assert nodes.cannot_pass_to_lock([], rounds=3, limit=3) == []


@pytest.mark.parametrize("findings, rounds, limit, sent", [
    ([WEAK, NEVER, OTHER], 2, 2, [WEAK, NEVER]),
    ([NAMED, NO_NAME, OTHER], 5, 3, [NAMED, NO_NAME]),
], ids=["only-checks-a-status", "a-control-found-by-no-name-past-the-limit"])
def test_at_or_past_the_limit_weak_tests_go_back_and_other_findings_do_not(findings, rounds, limit, sent):
    assert nodes.too_weak_to_lock(findings, rounds=rounds, limit=limit) == sent


@pytest.mark.parametrize("findings, rounds, limit, already_sent", [
    ([WEAK], 3, 2, True), ([WEAK], 1, 2, False), ([OTHER], 2, 2, False),
    ([NAMED], 5, 3, True), ([NAMED], 2, 3, False),
], ids=["twice", "before-the-limit", "not-weak", "control-twice", "control-before-the-limit"])
def test_nothing_goes_back_twice_or_before_the_limit(findings, rounds, limit, already_sent):
    assert nodes.too_weak_to_lock(findings, rounds=rounds, limit=limit, already_sent=already_sent) == []


def test_the_review_at_its_limit_sends_a_test_that_cannot_pass_back_instead_of_locking(tmp_path):
    root = a_service_suite(tmp_path, NO_PRODUCT_CAN_PASS)

    update, _ = reviewed(root, measured(FAILED), rounds=nodes.MAX_ACCEPTANCE_ROUNDS)

    assert update["stage"] == "acceptance_author"
    assert update["acceptance_feedback"][0].startswith("Repair only the tests named below")
    assert any("response.status()" in item for item in update["acceptance_feedback"][1:])
    assert not suite.is_locked(root)


def test_the_review_at_its_limit_sends_a_weak_test_back_and_keeps_other_findings_open(tmp_path):
    root = a_service_suite(tmp_path, A_FAIR_TEST)

    update, _ = reviewed(root, measured(PASSED), rounds=nodes.MAX_ACCEPTANCE_ROUNDS,
                         review=qa_lead(False, WEAK, OTHER))

    assert update["stage"] == "acceptance_author"
    assert update["acceptance_feedback"][0].startswith("Strengthen only the tests named below")
    assert update["acceptance_feedback"][1:] == [WEAK]
    assert not suite.is_locked(root)


AT_THE_LOCK = {
    "AC-11 (tag filter test): The test at api.spec.js:64 creates two bookmarks (tagged and untagged) but only deletes "
    "the tagged one on line 76. The untagged bookmark remains in the store, which causes the later AC-12 invalid JSON "
    "test (api.spec.js:159) to fail its assertion that the entire list is empty — even though the product "
    "correctly rejected invalid input. The tag filter test must also delete its untagged bookmark.": "blocking",
    "AC-12 (invalid JSON test): The test at api.spec.js:159 asserts `expect(list).toEqual([])`, requiring the entire "
    "bookmark list to be empty. This is fragile because any prior test that left data (as the tag filter test does, "
    "see above) would cause this test to fail regardless of whether the product correctly handled the invalid JSON. "
    "The assertion should check only that no bookmark with URL matching the failed request exists, consistent with "
    "all other AC-12 validation tests.": "major",
    "AC-12 error messages not verified: Several AC-12 tests check `expect(body).toHaveProperty('error')` but do not "
    "verify the exact error message (e.g., 'Title is required', 'URL must start with http:// or https://', 'Invalid "
    "JSON'). The brief's interface contract specifies these exact messages. Tests should assert the exact message to "
    "ensure the product returns the correct human-readable errors.": "minor",
}


def test_the_tests_that_fail_on_a_correct_product_go_back_for_one_repair_then_the_suite_locks(tmp_path):
    findings = list(AT_THE_LOCK)

    first = suite_gate.repair_before_the_lock(tmp_path, findings, dict(AT_THE_LOCK))
    again = suite_gate.repair_before_the_lock(tmp_path, findings, dict(AT_THE_LOCK))

    assert first == [nodes.REPAIR_ONLY, *findings[:2]]
    assert again == []


WRONG_AFTER_THE_REPAIR = (
    "AC-2: test_empty_cells asserts the most common name is \"Gadget\", but each name appears exactly once. The "
    "specification breaks ties by first appearance, so \"Widget\" is right. No product that meets the criteria can pass "
    "this test. Change the expectation to \"Widget\".")
LEFT_BEHIND = next(iter(AT_THE_LOCK))


def test_a_test_the_review_after_the_repair_says_no_product_can_pass_goes_back_alone_and_once(tmp_path):
    graded = {**AT_THE_LOCK, WRONG_AFTER_THE_REPAIR: "blocking"}
    suite_gate.repair_before_the_lock(tmp_path, [LEFT_BEHIND], graded)

    second = suite_gate.repair_before_the_lock(tmp_path, [LEFT_BEHIND, WRONG_AFTER_THE_REPAIR], graded)
    third = suite_gate.repair_before_the_lock(tmp_path, [WRONG_AFTER_THE_REPAIR], graded)

    assert second == [nodes.REPAIR_ONLY, WRONG_AFTER_THE_REPAIR]
    assert third == []


def test_findings_that_only_ask_for_closer_checks_lock_as_before(tmp_path):
    minor = [finding for finding, severity in AT_THE_LOCK.items() if severity == "minor"]

    assert suite_gate.repair_before_the_lock(tmp_path, minor, dict(AT_THE_LOCK)) == []


@pytest.mark.parametrize("note", [nodes.REPAIR_ONLY, nodes.STRENGTHEN_ONLY], ids=["repair-only", "strengthen-only"])
def test_the_notes_avoid_the_banned_words(note):
    assert not BANNED.search(note)
