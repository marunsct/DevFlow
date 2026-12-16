// Quality tests for the guestbook-app benchmark (first contact, held out): the brief's stated rules at their edges.
// Run by the scorer beside the hidden tests, never shown to the harness; the product is used through `guestbook.mjs`.
import { test, expect } from '@playwright/test';
import { QUICK, entries, named, open, reload, shown, sign, signed, unique } from './guestbook.mjs';

test.use({ actionTimeout: 5000 });

// "A message is shown exactly as it was typed: if someone types something like `<b>hello</b>`, the page shows those
// characters and never treats them as part of the page."
test('markup in a message is shown as typed and never run', async ({ page }) => {
  await open(page);
  const name = unique('Mallory');
  const message = `<img src=x onerror="window.__ran=1"><b>${unique('bold')}</b>`;
  await signed(page, name, message);
  await reload(page);
  await expect(shown(page, message).first()).toBeVisible(QUICK);
  expect(await page.evaluate(() => window.__ran)).toBeUndefined();
});

// "a message may be at most 280 characters (exactly 280 is fine)"
test('a message of exactly 280 characters is taken', async ({ page, request }) => {
  await open(page);
  const name = unique('Sven');
  const message = 'y'.repeat(280);
  expect((await request.post('/api/entries', { data: { name, message } })).status()).toBe(201);
  const found = named(await entries(request), name);
  expect(found.length).toBe(1);
  expect(found[0].message).toBe(message);
});

// "An entry needs a name and a message: one that is empty or only spaces is refused ... The server answers 400 to
// anything it refuses and saves nothing"
test('a name or a message of only spaces is refused with 400 and nothing is saved', async ({ page, request }) => {
  await open(page);
  const name = unique('Una');
  expect((await request.post('/api/entries', { data: { name: '   ', message: name } })).status()).toBe(400);
  expect((await request.post('/api/entries', { data: { name, message: '    ' } })).status()).toBe(400);
  const list = await entries(request);
  expect(named(list, name).length + list.filter((entry) => entry && entry.message === name).length).toBe(0);
});

// "An entry needs a name and a message ... the page adds no entry then either."
test('the page adds no entry without a message', async ({ page, request }) => {
  await open(page);
  const name = unique('Viktor');
  await sign(page, name, '');
  await page.waitForTimeout(1500);
  await expect(shown(page, name)).toHaveCount(0);
  await reload(page);
  await expect(shown(page, name)).toHaveCount(0);
  expect(named(await entries(request), name).length).toBe(0);
});
