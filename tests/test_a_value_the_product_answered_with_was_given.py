"""A value a test makes while sending it to the product, and reads back from its answer, was given to the product.

Measured on one run: `const bm = await (await request.post('/api/bookmarks', { data: { title: `x-${Date.now()}` } })).json()`
then `hasText: bm.title` was read as a value the test made and never gave; the locked suite went back to its writers
four times for it, over an hour.
"""
import pytest

from app.stacks.packs import _javascript as js

GIVEN = """
test('[AC-4] deleting while filtered', async ({ page, request }) => {
  const bmDeleteMe = await (await request.post('/api/bookmarks', { data: { title: `delete-${Date.now()}`, url: 'https://d.com' } })).json();
  await page.goto('/');
  await expect(page.getByRole('listitem').filter({ hasText: bmDeleteMe.title })).toBeVisible();
});
"""
NEVER_GIVEN = """
test('[AC-1] add', async ({ page }) => {
  const title = `note-${Date.now()}`;
  await page.goto('/');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('listitem').filter({ hasText: title })).toBeVisible();
});
"""


def test_a_text_locator_with_regex_escapes_is_a_pattern_given_as_text():
    """Measured on one run: `filter({ hasText: 'Lifecycle task \\\\(edited\\\\)' })` - backslashes meant for a regular
    expression, in a string, so Playwright looked for the backslashes - failed every round until a dispute named it."""
    spec = ("test('[AC-13] lifecycle', async ({ page }) => {\n"
            "  await expect(page.getByRole('listitem').filter({ hasText: 'Lifecycle task \\\\(edited\\\\)' })).toBeVisible();\n"
            "  await expect(page.getByText('Saved (2)')).toBeVisible();\n"
            "});\n")
    assert js.locators_matching_a_pattern_as_text(spec) == [2]


SENT_BY_A_HELPER = """
async function createItem(request, opts = {}) {
  const title = opts.title || `item-${Date.now()}`;
  const res = await request.post('/api/items', { data: { title } });
  expect(res.status()).toBe(201);
  return { response: res, body: await res.json() };
}

test('[AC-7] search returns the match', async ({ request }) => {
  const match = await createItem(request, { title: `kw-${Date.now()}` });
  const body = await (await request.get('/api/items?search=kw')).json();
  const ids = body.items.map((t) => t.id);
  expect(ids).toContain(match.body.id);
});
"""

MADE_BY_A_HELPER = """
function freshTitle() {
  return `item-${Date.now()}`;
}

test('[AC-1] add', async ({ page }) => {
  const title = freshTitle();
  await page.goto('/');
  await expect(page.getByText(title)).toBeVisible();
});
"""


@pytest.mark.parametrize("spec", [GIVEN, SENT_BY_A_HELPER], ids=["sent in its own making", "sent by a helper"])
def test_a_value_sent_to_the_product_is_given(spec):
    assert js.expects_what_it_never_gave(spec) == []


@pytest.mark.parametrize("spec", [NEVER_GIVEN, MADE_BY_A_HELPER], ids=["made in the test", "made by a helper"])
def test_a_value_never_given_is_still_found(spec):
    assert [value for _, _, value in js.expects_what_it_never_gave(spec)] == ["title"]
