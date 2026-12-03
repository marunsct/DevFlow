"""A page test that expects the page's "nothing yet" words on a service every test writes to cannot pass (LF.1997).

Measured on one full-stack run: a locked page test commented that it removed the records earlier tests made, removed
none, and expected the page's empty-state words. The suite starts one service for all its tests and never empties it;
the page it failed on listed seven records other tests made. The failure went to two fixers as a page defect, and the
dispute that called it wrong came after the run could reclassify no more tests, so its criterion shipped deferred. Only
text is read here: no suite runs.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.acceptance import junit, requests, suite
from app.acceptance.criteria import Criterion
from app.agents import suite_dispute
from app.stacks import contract, pack_named
from app.stacks.packs import _javascript as js

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CORPUS = Path(__file__).parent / "fixtures" / "locked_suites"
EMPTY = "[AC-3] Empty state displays correctly on narrow screens"
ADDS = "[AC-3] Adding an entry works on narrow screens"
#: The measured shape: another test adds an entry; the empty-state test opens the page and expects the words.
SPEC = f"""import {{ test, expect }} from '@playwright/test';

test('{ADDS}', async ({{ page }}) => {{
  await page.setViewportSize({{ width: 375, height: 812 }});
  const title = `Mobile Add ${{Date.now()}}`;
  await page.goto('/');
  await page.getByLabel('Title', {{ exact: true }}).fill(title);
  await page.getByRole('button', {{ name: 'Add', exact: true }}).click();
  await expect(page.getByRole('listitem').filter({{ hasText: title }})).toBeVisible();
}});

test('{EMPTY}', async ({{ page }}) => {{
  await page.setViewportSize({{ width: 375, height: 812 }});
  // Ensure no entries exist by deleting any that might be there from previous tests
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-ready', 'true');
  const emptyMessage = page.getByText('No entries yet. Add one above!');
  await expect(emptyMessage).toBeVisible();
}});
"""
#: What the runner and the harness kept of the failure, as on that run: the page listed other tests' records.
LISTED = ("Error: expect(locator).toBeVisible() failed\n\nLocator: getByText('No entries yet. Add one above!')\n"
          "Expected: visible\nError: element(s) not found\n\nWhat the page showed when this failed:\n- main:\n"
          "  - list:\n    - listitem:\n      - text: Test Entry 1796271262280 Author A\n")
#: The same failure on a page that listed nothing: the product lacks the words, and that is the product's.
NOTHING_LISTED = LISTED.split("  - list:")[0] + "  - heading \"Entries\" [level=1]\n"


def _workspace(tmp_path: Path, spec: str = SPEC, pack: str = "fullstack-node", **others: str) -> Path:
    contract.write(tmp_path, pack_named(pack), "entries", "Entries")
    folder = tmp_path / "entries" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "layout.spec.js").write_text(spec, encoding="utf-8")
    for name, text in others.items():
        (folder / f"{name}.spec.js").write_text(text, encoding="utf-8")
    return tmp_path


def _empty_state(found: list[str]) -> list[str]:
    return [item for item in found if "remove every record the service lists" in item]


def _locked_and_measured(root: Path, message: str, outcome: str = "failed") -> suite.AcceptanceResult:
    suite.save_criteria(root, [Criterion("AC-3", "usable on narrow screens", "brief")])
    suite.lock(root)
    return suite.AcceptanceResult(ran=True, report=junit.Report(found=True, tests=[
        junit.TestResult(name=f"layout.spec.js › {EMPTY}", outcome=outcome, message=message),
        junit.TestResult(name=f"layout.spec.js › {ADDS}", outcome="passed")]))


def test_the_measured_test_goes_back_before_the_lock_naming_its_line_words_and_how_to_make_the_state(tmp_path):
    root = _workspace(tmp_path)

    [found] = _empty_state(suite.tests_that_cannot_pass(root, suite.AcceptanceResult(ran=False)))

    assert found.startswith("`entries/acceptance/layout.spec.js` line 18:")
    assert f"`{EMPTY}`" in found and '"No entries yet. Add one above!"' in found
    assert "before it opens the page" in found and "a comment that says so removes nothing" in found


#: The empty-state test alone in its file.
ALONE = "import { test, expect } from '@playwright/test';\ntest('" + EMPTY + SPEC.split(EMPTY, 1)[1]


def test_records_made_by_another_file_are_enough(tmp_path):
    root = _workspace(tmp_path, ALONE, saves=SPEC.split(f"test('{EMPTY}'")[0])

    assert [item.split(":", 1)[0] for item in suite.tests_that_wait_for_an_empty_store(root)] == [
        "`entries/acceptance/layout.spec.js` line 8"]


def _one(lines: str) -> str:
    return SPEC.split(f"test('{EMPTY}'")[0] + f"""test('{EMPTY}', async ({{ page, request }}) => {{
  await page.goto('/');
{lines}
}});
"""


@pytest.mark.parametrize("lines", [
    # The store emptied first, in a loop or by a call that says so.
    "  for (const e of await (await request.get('/api/entries')).json()) await request.delete(`/api/entries/${e.id}`);\n"
    "  await page.reload();\n  await expect(page.getByText('No entries yet')).toBeVisible();",
    "  await resetStore(request);\n  await expect(page.getByText('No entries yet')).toBeVisible();",
    # Something done on the page first: a refusal's words, a search with no match.
    "  await page.getByRole('button', { name: 'Add' }).click();\n"
    "  await expect(page.getByText('The title is empty')).toBeVisible();",
    "  await page.getByLabel('Search').fill('zz-no-match');\n  await expect(page.getByText('Nothing to show')).toBeVisible();",
    # Its own record made and removed: what it checks is its own doing.
    "  await request.post('/api/entries', { data: { title: 'mine' } });\n"
    "  await expect(page.getByText('No entries yet')).toBeVisible();",
    # Asserted absent, not shown.
    "  await expect(page.getByText('No entries yet')).not.toBeVisible();",
    # Words that are not a page with nothing on it.
    "  await expect(page.getByText('Entries')).toBeVisible();",
], ids=["emptied-in-a-loop", "emptied-by-a-call", "refused-after-acting", "searched", "own-record", "negated",
        "other-words"])
def test_a_test_that_makes_the_state_itself_or_asserts_something_else_is_left_alone(lines):
    assert js.waits_for_an_empty_store(_one(lines)) == []


def test_the_words_held_by_the_locator_s_text_are_read_too():
    found = js.waits_for_an_empty_store(_one("  await expect(page.getByRole('status')).toHaveText('Nothing here yet');"))
    assert [(title, words) for _, title, words in found] == [(EMPTY, "Nothing here yet")]


@pytest.mark.parametrize("spec", [
    # Hooks that may empty the store before each test.
    "test.beforeEach(async ({ request }) => { await request.delete('/api/entries'); });\n" + SPEC,
    # The page's service answered by the test itself.
    SPEC.replace("  await page.goto('/');\n  await expect(page.locator", "  await page.route('**/api/entries', r => "
                 "r.fulfill({ json: [] }));\n  await page.goto('/');\n  await expect(page.locator"),
    # Each test signed in as a user of its own.
    "test.use({ storageState: 'user.json' });\n" + SPEC,
    # No other test makes a record.
    ALONE,
], ids=["emptied-by-a-hook", "answered-by-the-test", "signed-in", "nothing-else-made"])
def test_a_file_whose_page_may_list_only_its_own_records_is_left_alone(spec):
    assert js.waits_for_an_empty_store(spec) == []


def test_a_suite_whose_tests_each_have_their_own_store_is_not_read(tmp_path):
    assert suite.tests_that_wait_for_an_empty_store(_workspace(tmp_path, pack="browser-javascript")) == []


def test_once_locked_a_failure_on_a_page_listing_records_is_the_suite_s(tmp_path):
    root = _workspace(tmp_path)

    [found] = suite.tests_that_wait_for_an_empty_store(root, _locked_and_measured(root, LISTED))

    assert "listed records this test never made" in found


@pytest.mark.parametrize("message, outcome", [(NOTHING_LISTED, "failed"), ("", "passed")],
                         ids=["page-listed-nothing", "passed"])
def test_once_locked_a_page_that_listed_nothing_or_a_pass_names_nothing(tmp_path, message, outcome):
    root = _workspace(tmp_path)
    assert suite.tests_that_wait_for_an_empty_store(root, _locked_and_measured(root, message, outcome)) == []


def test_the_dispute_is_told_what_the_code_shows(tmp_path):
    root = _workspace(tmp_path)

    shown = suite.what_the_code_shows_of(root, [f"layout.spec.js › {EMPTY}", f"layout.spec.js › {ADDS}"])
    text = suite_dispute.build_dispute_request(
        [(EMPTY, "AC-3: x", "element(s) not found")], "code", "brief", shared_service=True,
        found_in_the_code=[finding for _, finding in shown])["messages"][0]["content"]

    assert [name for name, _ in shown] == [f"layout.spec.js › {EMPTY}"]
    assert "remove every record the service lists" in text


def test_the_finding_speaks_of_the_test_in_plain_words(tmp_path):
    [finding] = suite.tests_that_wait_for_an_empty_store(_workspace(tmp_path))
    assert "about the test, not the product" in finding
    assert not BANNED.search(finding)


def test_the_stored_suites_that_passed_their_hidden_tests_give_no_finding():
    paths = sorted(CORPUS.rglob("*.spec.*"))
    found = {str(path.relative_to(CORPUS)): hits for path in paths
             if (hits := js.waits_for_an_empty_store(path.read_text(encoding="utf-8", errors="replace")))}
    assert len(paths) >= 100
    assert found == {}


def test_the_suite_s_writer_and_reviewer_are_told_to_make_the_empty_state_themselves():
    rule = requests.TESTS_ASSUME_ONLY_WHAT_THEY_MADE
    assert "removes every record through the product before it opens the page" in rule
    assert not BANNED.search(rule)
