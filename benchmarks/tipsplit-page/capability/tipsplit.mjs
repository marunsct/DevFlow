// How the tipsplit tests use the page (first contact, held out). The same file is in `hidden/` and `quality/`.
//
// The brief names everything the tests read: the number fields labelled "Bill", "Tip %" and "People" (found by their
// accessible label, exactly), the results in the elements with the ids `tip`, `total` and `each`, and the message in
// the element with the id `message`. A result is read from its element's text: the amount is the number written with
// two decimals in it (a currency sign or a word beside it is allowed, since the brief does not forbid one); an empty
// result is one with no digit in it. The page is served as static files, as `scripts/bench/score.py` serves a
// browser_app. A part the rig cannot find throws "rig could not find ...", within a few seconds.
// It has no `.spec` in its name, so the runner reads no test from it.
import { expect } from '@playwright/test';

export const QUICK = { timeout: 4000 };

export const field = (page, label) => page.getByLabel(label, { exact: true }).first();
export const result = (page, id) => page.locator(`#${id}`).first();

export async function open(page) {
  await page.goto('/');
  for (const label of ['Bill', 'Tip %', 'People']) {
    try {
      await field(page, label).waitFor({ state: 'visible', timeout: 4000 });
    } catch {
      throw new Error(`rig could not find a field labelled "${label}"`);
    }
  }
}

// Sets a field the way a person does: clears it and types the value (fill fires the input events a page listens to).
export async function set(page, label, value) {
  await field(page, label).fill(String(value), QUICK);
}

export async function textOf(page, id) {
  const element = result(page, id);
  if (!(await element.count())) throw new Error(`rig could not find the element with the id "${id}"`);
  return ((await element.textContent()) || '').trim();
}

// Whether a result's text shows the amount written with two decimals, as a number of its own.
export const showsAmount = (text, amount) => new RegExp(`(^|[^\\d.,])${amount.replace('.', '\\.')}(?![\\d])`).test(text);

export async function expectAmounts(page, amounts) {
  for (const [id, amount] of Object.entries(amounts)) {
    await expect.poll(async () => showsAmount(await textOf(page, id), amount),
      { ...QUICK, message: `#${id} shows ${amount}` }).toBe(true);
  }
}

export async function expectEmptyResults(page) {
  for (const id of ['tip', 'total', 'each']) {
    await expect.poll(async () => /\d/.test(await textOf(page, id)), { ...QUICK, message: `#${id} is left empty` })
      .toBe(false);
  }
}

export async function expectMessage(page) {
  const message = result(page, 'message');
  await expect(message, 'a message says what is wrong').toBeVisible(QUICK);
  await expect(message).not.toHaveText(/^\s*$/, QUICK);
}
