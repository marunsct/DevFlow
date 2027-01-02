"""Before its first lock, a suite is read for tests that no right product passes, or that read their result too early.

Each case was locked on a measured run and found again only after a build: nine expectations of a bare number where
the specification fixes `Finished: N` (two hidden criteria and a stopped run); records narrowed by "Sum AC5" where
the test's own are "Summing Lions AC5"; a wait for "cancelled" in a row the test itself named "Cancelled-..."; a form
sent without the one field the create refuses to go without. A finding sends a right suite back for many minutes, so
each has its near misses here, and the same finding is raised once.
"""
from __future__ import annotations

import re

import pytest

from app.acceptance import suite
from the_acceptance_review import a_service_suite, measured, recorded_checks, reviewed, saved_state

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
HEAD = "import { test, expect } from '@playwright/test';\n"
NUMBER, MARKER, WAIT, FIELD = (
    "numbers_expected_without_their_label", "markers_no_value_holds", "waits_its_own_text_meets",
    "forms_sent_without_a_required_field")
OURS = {NUMBER, MARKER, WAIT, FIELD}

SAYS_FINISHED = ('- Finished count: a region with accessible name "Finished count" (found by that name), whose text is '
                 "`Finished: N`, the largest text on the page.\n")
WRITES_FINISHED = "- On opening, main.js renders 'Finished: N' into the region named \"Finished count\".\n"


def _a_suite(tmp_path, body, specification="", helpers=""):
    root = a_service_suite(tmp_path, HEAD + body, name="page.spec.js")
    if helpers:
        (root / "notes" / "acceptance" / "helpers.js").write_text(helpers)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "technical_specification.md").write_text(specification)
    return root


def _raised(root, rounds=1, **more):
    """(the checks of this reading that raised something, the update) of one review of the suite."""
    before = len(recorded_checks(root))
    update, _ = reviewed(root, measured(("page.spec.js › [AC-1] holds", "failed", "Error: expect(received)")),
                         rounds=rounds, **more)
    return [check for check in recorded_checks(root)[before:] if check in OURS], update


def _a_page_test(*lines):
    return "test('[AC-1] holds', async ({ page, request }) => {\n  await page.goto('/');\n  " + "\n  ".join(lines) + "\n});\n"


COUNT = "const count = page.getByRole('region', { name: 'Finished count' });"
BEFORE = "const before = Number((await page.getByText('x').count()));"


@pytest.mark.parametrize("specification, lines, helpers", [
    (SAYS_FINISHED, [COUNT, BEFORE, "await expect(count).toHaveText(String(before + 1));"], ""),
    (WRITES_FINISHED, ["await expect(page.getByRole('region', { name: 'Finished count' })).toHaveText('3');"], ""),
    (SAYS_FINISHED, [COUNT, "await expect(count).toHaveText(/^\\d+$/);"], ""),
    (SAYS_FINISHED, [BEFORE, "await expect(finished(page)).toHaveText(`${before + 1}`);"],
     "export function finished(page) {\n  return page.getByRole('region', { name: 'Finished count' });\n}\n"),
], ids=["string-of-a-sum", "text-written-into-it", "digits-alone", "found-by-a-shared-helper"])
def test_a_number_alone_where_the_specification_gives_it_words_goes_back(tmp_path, specification, lines, helpers):
    root = _a_suite(tmp_path, _a_page_test(*lines), specification, helpers)

    checks, update = _raised(root)

    assert checks == [NUMBER] and update["stage"] == "acceptance_author"
    said = next(line for line in update["acceptance_feedback"] if "a number alone" in line)
    assert "`Finished: N`" in said and "[AC-1] holds" in said


@pytest.mark.parametrize("specification, line", [
    (SAYS_FINISHED, "await expect(count).toHaveText(`Finished: ${before + 1}`);"),
    (SAYS_FINISHED, "await expect(count).toContainText(String(before + 1));"),
    (SAYS_FINISHED, "await expect(count).toHaveText(/\\d+/);"),
    (SAYS_FINISHED, "await expect(count).not.toHaveText(String(before));"),
    (SAYS_FINISHED, "await expect(count.getByTestId('value')).toHaveText(String(before + 1));"),
    (SAYS_FINISHED, "await expect(page.getByRole('region', { name: 'Total' })).toHaveText('3');"),
    (SAYS_FINISHED + '- The region named "Finished count" shows `N`.\n', "await expect(count).toHaveText('3');"),
    (SAYS_FINISHED + '- "Finished count" holds the number alone.\n', "await expect(count).toHaveText('3');"),
    ('- A region named "Finished count" near the top.\n', "await expect(count).toHaveText('3');"),
    ("", "await expect(count).toHaveText('3');"),
], ids=["the-whole-text", "contains", "digits-anywhere", "not", "something-inside-it", "another-control",
        "the-specification-gives-two-texts", "the-specification-says-a-number", "no-text-fixed", "no-specification"])
def test_a_number_the_specification_may_show_so_is_left_alone(tmp_path, specification, line):
    root = _a_suite(tmp_path, _a_page_test(COUNT, BEFORE, line), specification)

    assert _raised(root)[0] == []


ROWS_FOR = ("async function rowsFor(request, marker) {\n  const table = await (await request.get('/table')).json();\n"
            "  return table.filter((row) => row.team.includes(marker));\n}\n")


def _a_table_test(marker, one, *lines, head=ROWS_FOR):
    return head + "\n".join([
        "test('[AC-1] holds', async ({ request }) => {", f"  const marker = {marker};", f"  const one = {one};",
        "  await request.post('/teams', { data: { name: one } });",
        *(f"  {line}" for line in lines or ("const rows = await rowsFor(request, marker);",
                                            "expect(rows.length).toBe(1);")), "});\n"])


def test_records_narrowed_by_a_text_no_value_of_the_test_holds_go_back(tmp_path):
    root = _a_suite(tmp_path, _a_table_test("'Sum AC5'", "'Summing Lions AC5'"))

    checks, update = _raised(root)

    assert checks == [MARKER] and update["stage"] == "acceptance_author"
    assert any('"Sum AC5"' in line and '"Summing Lions AC5"' in line for line in update["acceptance_feedback"])


@pytest.mark.parametrize("body", [
    _a_table_test("'Lions AC5'", "'Summing Lions AC5'"),
    _a_table_test("'sum ac5'", "'The Sum AC5'"),
    _a_table_test("'Sum AC5'", "`${marker} Lions`"),
    _a_table_test("'Sum AC5'", "nameOf('Lions AC5')", head=ROWS_FOR + "function nameOf(text) { return 'Sum AC5' + text; }\n"),
    _a_table_test("'Sum AC5'", "'Summing Lions AC5'", "expect(await rowsFor(request, marker)).toEqual([]);"),
    _a_table_test("'Sum AC5'", "'Summing Lions AC5'", "await request.post('/teams', { data: { name: marker } });",
                  "expect((await rowsFor(request, marker)).length).toBe(1);"),
    _a_table_test("'Sum AC5'", "'Summing Lions AC5'")
    + "test.beforeAll(async ({ request }) => {\n  await request.post('/teams', { data: { name: 'Old Sum AC5' } });\n});\n",
], ids=["held", "held-in-another-case", "built-from-the-marker", "named-by-a-function", "nothing-expected",
        "the-marker-itself-is-sent", "written-elsewhere-in-the-file"])
def test_a_marker_that_may_be_held_is_left_alone(tmp_path, body):
    assert _raised(_a_suite(tmp_path, body))[0] == []


ROW = "function rowFor(page, text) {\n  return page.getByRole('row').filter({ hasText: text });\n}\n"
ACT = "await row.getByRole('button', { name: 'Cancel order' }).click();"


@pytest.mark.parametrize("found, wait", [
    ("rowFor(page, `Cancelled-${marker}`)", "await expect(row).toContainText(/cancelled/i);"),
    ("page.getByRole('row').filter({ hasText: 'Cancelled order 7' })",
     "await expect(row).toContainText('cancelled', { ignoreCase: true });"),
], ids=["through-a-helper", "written-out"])
def test_a_wait_the_test_s_own_text_already_meets_goes_back(tmp_path, found, wait):
    root = _a_suite(tmp_path, ROW + _a_page_test(f"const row = {found};", ACT, wait))

    checks, update = _raised(root)

    assert checks == [WAIT] and update["stage"] == "acceptance_author"
    assert any('waits for "cancelled"' in line for line in update["acceptance_feedback"])


@pytest.mark.parametrize("found, steps", [
    ("rowFor(page, 'Buy milk')", [ACT, "await expect(row).toContainText('Buy milk');"]),
    ("rowFor(page, 'Buy milk')", [ACT, "await expect(row).toContainText(/buy milk/i);"]),
    ("rowFor(page, `Order-${marker}`)", [ACT, "await expect(row).toContainText(/cancelled/i);"]),
    ("rowFor(page, `Cancelled-${marker}`)", ["await expect(row).toContainText(/cancelled/i);", ACT]),
    ("rowFor(page, `Cancelled-${marker}`)", [ACT, "await expect(row).toContainText('cancelled');"]),
    ("rowFor(page, `Cancelled-${marker}`)", [ACT, "await expect(row.getByTestId('state')).toContainText(/cancelled/i);"]),
], ids=["its-own-text", "its-whole-text", "another-text", "before-the-act", "case-tells-them-apart", "looked-for-inside"])
def test_a_wait_only_the_product_can_meet_is_left_alone(tmp_path, found, steps):
    assert _raised(_a_suite(tmp_path, ROW + _a_page_test(f"const row = {found};", *steps)))[0] == []


CREATE = ('- `POST /products` - body `{"sku", "name", "category", "price_cents", "stock"}`. 201 with the product. '
          "422 for a missing field.\n- `GET /products` - query `category` (optional, exact match).\n")
FILLED = [f"await page.getByLabel('{label}').fill('{value}');"
          for label, value in (("SKU", "A-1"), ("Product name", "Widget"), ("Price (cents)", "750"), ("Stock", "6"))]
SEND = "await page.getByRole('button', { name: 'Create product' }).click();"
SHOWN = "await expect(page.getByRole('row').filter({ hasText: 'Widget' })).toHaveCount(1);"


def test_a_form_sent_without_the_one_field_the_create_needs_goes_back(tmp_path):
    root = _a_suite(tmp_path, _a_page_test(*FILLED, SEND, SHOWN), CREATE)

    checks, update = _raised(root)

    assert checks == [FIELD] and update["stage"] == "acceptance_author"
    assert any("`category`" in line and "POST /products" in line for line in update["acceptance_feedback"])


@pytest.mark.parametrize("specification, steps", [
    (CREATE, [*FILLED, "await page.getByLabel('Category').fill('tools');", SEND, SHOWN]),
    (CREATE, [*FILLED, "await page.getByLabel('Category').selectOption('tools');", SEND, SHOWN]),
    (CREATE, [*FILLED, SEND, "await expect(page.getByText('Category is required')).toBeVisible();"]),
    (CREATE, [*FILLED, SEND, "await expect(page.getByRole('row')).toHaveCount(0);"]),
    (CREATE, [*FILLED, "await fillTheRest(page);", SEND, SHOWN]),
    (CREATE, [*FILLED[:2], SEND, SHOWN]),
    (CREATE, [*FILLED, "await page.getByLabel('Supplier').fill('x');", SEND, SHOWN]),
    (CREATE + "- The form's category is a dropdown with four choices.\n", [*FILLED, SEND, SHOWN]),
    (CREATE + "- `category` defaults to 'general'.\n", [*FILLED, SEND, SHOWN]),
    (CREATE.replace(" 422 for a missing field.", ""), [*FILLED, SEND, SHOWN]),
], ids=["filled", "chosen", "refusal-by-its-message", "refusal-by-nothing-added", "a-helper-may-fill-it", "two-missing",
        "another-form", "a-choice-made-for-the-person", "a-default", "not-said-to-be-refused"])
def test_a_form_that_may_be_complete_or_is_meant_to_be_refused_is_left_alone(tmp_path, specification, steps):
    assert _raised(_a_suite(tmp_path, _a_page_test(*steps), specification))[0] == []


WRONG = _a_page_test(COUNT, "await expect(count).toHaveText('3');")


def test_the_same_finding_sends_the_suite_back_once(tmp_path):
    root = _a_suite(tmp_path, WRONG, SAYS_FINISHED)

    first, _ = _raised(root, rounds=1)
    second, update = _raised(root, rounds=2)

    assert first == [NUMBER]
    assert second == [] and update["stage"] != "acceptance_author"


def test_at_the_review_s_limit_it_goes_back_when_a_repair_is_left_and_is_not_raised_when_none_is(tmp_path):
    left = _a_suite(tmp_path / "left", WRONG, SAYS_FINISHED)
    spent = _a_suite(tmp_path / "spent", WRONG, SAYS_FINISHED)

    _, sent = _raised(left, rounds=3)
    checks, locked = _raised(spent, rounds=4, saved={"cannot_pass_repaired_once": True})

    assert sent["stage"] == "acceptance_author" and sent["acceptance_feedback"][0].startswith("Repair only the tests")
    assert checks == [] and locked["stage"] != "acceptance_author"
    assert saved_state(spent).get("lock")


def test_a_suite_reopened_after_its_lock_is_not_read_again(tmp_path):
    root = _a_suite(tmp_path, WRONG, SAYS_FINISHED)
    suite.lock(root)
    suite.repairing(root, ["[AC-1] holds"])
    suite.unlock(root)

    assert _raised(root)[0] == []


SIGN_IN = ("await page.getByLabel('Username').fill('ann');", "await page.getByLabel('Password').fill('secret-1');")


def _two_page_tests(*second):
    first = _a_page_test(*SIGN_IN, "await page.getByRole('button', { name: 'Sign in' }).click();")
    return first + _a_page_test(*second).replace("[AC-1] holds", "[AC-1] registers")


def _told_to_the_qa_lead(root):
    _, asked = reviewed(root, measured(("page.spec.js › [AC-1] holds", "passed"),
                                       ("page.spec.js › [AC-1] registers", "passed")))
    return asked[-1]["initial_request"]["messages"][-1]["content"]


REGISTER = "await page.getByRole('button', { name: 'Create account' }).click();"


def test_the_qa_lead_is_told_of_tests_that_use_different_controls_from_one_opening_page(tmp_path):
    told = _told_to_the_qa_lead(_a_suite(tmp_path, _two_page_tests(*SIGN_IN, REGISTER)))

    assert "on the page as it opens" in told and '"Sign in"' in told and '"Create account"' in told


def test_the_qa_lead_is_told_nothing_when_a_test_first_shows_the_other_form(tmp_path):
    told = _told_to_the_qa_lead(_a_suite(tmp_path, _two_page_tests(
        "await page.getByRole('link', { name: 'Create an account' }).click();", *SIGN_IN, REGISTER)))

    assert "on the page as it opens" not in told


def test_what_the_writers_and_the_qa_lead_are_told_avoids_the_banned_words(tmp_path):
    body = (_a_page_test(COUNT, "await expect(count).toHaveText('3');")
            + ROW + _a_page_test("const row = rowFor(page, 'Cancelled order 7');", ACT,
                                 "await expect(row).toContainText(/cancelled/i);")
            + _a_page_test(*FILLED, SEND, SHOWN) + _a_table_test("'Sum AC5'", "'Summing Lions AC5'"))
    root = _a_suite(tmp_path, body, SAYS_FINISHED + CREATE)

    from app.acceptance.read_before_the_lock import findings, first_steps_that_differ

    told = findings(root, SAYS_FINISHED + CREATE)
    advice = first_steps_that_differ(_a_suite(tmp_path / "two", _two_page_tests(*SIGN_IN, REGISTER)))

    assert set(told) == OURS and advice
    assert not BANNED.search("\n".join([*(line for lines in told.values() for line in lines), *advice]))
