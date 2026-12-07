"""Tests that acceptance tests accessing storage before page.goto are rejected.

Every test starts on a blank page (about:blank). Evaluating storage operations
like localStorage.clear() on about:blank causes a browser SecurityError:
Access is denied for this document. Navigating with page.goto must happen first.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.acceptance import suite
from app.stacks import contract, pack_named
from app.stacks.packs import _javascript as js

HEAD = "import { test, expect } from '@playwright/test';\n\n"
HELPER = """async function resetPage(page) {
  await page.evaluate(() => localStorage.clear());
  await page.goto('/');
}

test('[AC-1] Main heading visible', async ({ page }) => {
  await resetPage(page);
  await expect(page.locator('h1')).toBeVisible();
});
"""
GO_TO_APP = """async function goToApp(page) {
  await page.goto('/');
}

"""


@pytest.mark.parametrize(("code", "storage", "where"), [
    (HELPER, "localStorage", "resetPage"),
    ("""const reset = async (page) => {
  await page.evaluate(() => sessionStorage.clear());
  await page.goto('/');
};

test('[AC-1] Main heading visible', async ({ page }) => {
  await reset(page);
});
""", "sessionStorage", "reset"),
    ("""test.beforeEach(async ({ page }) => {
  await page.evaluate(() => localStorage.clear());
  await page.goto('/');
});
""", "localStorage", "beforeEach"),
    ("""test('[AC-1] Persistence check', async ({ page }) => {
  await page.evaluate(() => localStorage.clear());
  await page.goto('/');
});
""", "localStorage", "Persistence check"),
], ids=["helper", "arrow helper with session storage", "beforeEach", "the test itself"])
def test_storage_touched_before_the_page_is_opened_is_caught(code, storage, where) -> None:
    (problem,) = js.storage_before_page_open(HEAD + code)

    line, name, context = problem
    assert (line, name) == (4, storage)
    assert where in context


@pytest.mark.parametrize("code", [
    """async function resetPage(page) {
  await page.goto('/');
  await page.evaluate(() => localStorage.clear());
}

test('[AC-1] Main heading visible', async ({ page }) => {
  await resetPage(page);
});
""",
    """test.beforeEach(async ({ page }) => {
  await page.goto('/');
  await page.evaluate(() => localStorage.clear());
});
""",
    """test.beforeEach(async ({ page }) => {
  await page.goto('/');
});

test('[AC-1] Persistence check', async ({ page }) => {
  await page.evaluate(() => localStorage.clear());
});
""",
    # Measured on one run: `await goToApp(page)` opened the page and the test read storage after it; the suite was
    # reopened twice for it, about an hour of repair on a right test.
    GO_TO_APP + """test('[AC-4] Delete removes it from storage', async ({ page }) => {
  await goToApp(page);
  const raw = await page.evaluate(() => localStorage.getItem('k'));
  expect(raw).toBeNull();
});
""",
], ids=["helper opens first", "beforeEach opens first", "an earlier beforeEach opens it", "a helper opens it"])
def test_storage_touched_after_the_page_is_opened_is_allowed(code) -> None:
    assert js.storage_before_page_open(HEAD + code) == []


def test_storage_read_before_the_helper_opens_the_page_is_still_caught() -> None:
    code = HEAD + GO_TO_APP + """test('[AC-4] Reads too early', async ({ page }) => {
  const raw = await page.evaluate(() => localStorage.getItem('k'));
  await goToApp(page);
  expect(raw).toBeNull();
});
"""
    assert len(js.storage_before_page_open(code)) == 1


def test_suite_linter_reports_storage_before_page_open(tmp_path: Path) -> None:
    contract.write(tmp_path, pack_named("browser-javascript"), "notes", "Notes")
    acceptance_dir = tmp_path / "notes" / "acceptance"
    acceptance_dir.mkdir(parents=True)
    (acceptance_dir / "bad.spec.js").write_text(HEAD + HELPER, encoding="utf-8")

    (problem,) = suite.tests_that_access_storage_before_opening_the_page(tmp_path)

    assert "SecurityError" in problem
    assert "bad.spec.js" in problem


def test_no_banned_words_in_the_locators_rule() -> None:
    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", js.PLAYWRIGHT_LOCATORS_RULE, re.I)
