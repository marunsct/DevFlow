"""A browser test that reads the page once after changing it is frozen in a form that reads again until it matches.

Measured: the same product passed 9 of 10 and then 8 of 10; the test changed a book's status and read the count
once, before the page had answered. An earlier run failed for good on such a read.
"""
from __future__ import annotations

import pytest

from app.acceptance import suite
from app.stacks import page_reads

SPEC = """import { test, expect } from '@playwright/test';

async function finished(page) {
  return Number(await page.locator('#done').textContent());
}

async function addBook(page, title) {
  await page.getByLabel('Title').fill(title);
  return finished(page);
}

test('[AC-7] the count follows the status', async ({ page, request }) => {
  const before = await finished(page);
  expect(await finished(page), 'finishing a book raises the count').toBe(before + 1);
  expect(await page.getByRole('listitem').count()).toBe(2);
  expect(await addBook(page, 'Emma')).toBe(1);
  expect((await request.get('/books')).status()).toBe(200);
});
"""


def test_a_read_of_the_page_is_retried_and_an_action_or_a_service_answer_is_not():
    text, changed = page_reads.retrying(SPEC)

    assert changed == 2
    assert ("await expect.poll(async () => finished(page), { message: 'finishing a book raises the count' })"
            ".toBe(before + 1);") in text
    assert "await expect.poll(async () => page.getByRole('listitem').count()).toBe(2);" in text
    assert "expect(await addBook(page, 'Emma')).toBe(1);" in text
    assert "expect((await request.get('/books')).status()).toBe(200);" in text


@pytest.mark.parametrize("name", ["acceptance/books.spec.js", "acceptance/books.spec.ts"])
def test_the_locked_suite_holds_the_retried_form(tmp_path, name):
    (tmp_path / ".project-directory").write_text("library\n")
    spec = tmp_path / "library" / name
    spec.parent.mkdir(parents=True)
    spec.write_text(SPEC)

    suite.lock(tmp_path)

    assert "await expect.poll(async () => finished(page)" in spec.read_text()
