// Capability tests for the guestbook-app benchmark (combined plan 2026-12-22, item 6), written from brief.md alone and
// never shown to the harness. Each test holds one rule the brief states in one sentence that the hidden and quality
// sets do not check, and quotes it. Proven both ways by `scripts/bench/check_added_tests.py guestbook-app`
// (`capability-breaks.json`). The product is used through `guestbook.mjs`, the hidden set's own helper, unchanged;
// every test signs with names of its own, so they share the service.
import { test, expect } from '@playwright/test';
import { QUICK, entries, named, open, positions, reload, shown, sign, signed, unique } from './guestbook.mjs';

test.use({ actionTimeout: 5000 });

// The hidden set refuses a missing or empty message, the quality set a name of spaces; here the name is empty or
// missing.
// Brief: "An entry needs a name and a message: one that is empty or only spaces is refused"
test('the API refuses an entry with an empty or missing name with 400 and saves nothing', async ({ request }) => {
  const message = unique('No name given');
  for (const data of [{ name: '', message }, { message }]) {
    expect((await request.post('/api/entries', { data })).status(), JSON.stringify(data)).toBe(400);
  }
  expect((await entries(request)).filter((entry) => entry && entry.message === message).length).toBe(0);
});

// A name of spaces passes a field's own `required` check, so the page must still add nothing when it is refused.
// Brief: "The server answers 400 to anything it refuses and saves nothing; the page adds no entry then either."
test('the page adds no entry for a name of only spaces', async ({ page, request }) => {
  await open(page);
  const message = unique('Signed by nobody');
  await sign(page, '   ', message);
  await page.waitForTimeout(1500);
  await expect(shown(page, message)).toHaveCount(0);
  await reload(page);
  await expect(shown(page, message)).toHaveCount(0);
  expect((await entries(request)).filter((entry) => entry && entry.message === message).length).toBe(0);
});

// Signed on the page, a message one character over the limit is never shown or kept in full.
// Brief: "a message may be at most 280 characters ... The server answers 400 to anything it refuses and saves nothing;
// the page adds no entry then either."
test('the page adds no entry for a message over 280 characters', async ({ page, request }) => {
  await open(page);
  const name = unique('Wanda');
  const start = unique('Far too long');
  const message = start + 'z'.repeat(281 - start.length);
  await sign(page, name, message);
  await page.waitForTimeout(1500);
  await expect(shown(page, message)).toHaveCount(0);
  await reload(page);
  await expect(shown(page, message)).toHaveCount(0);
  const kept = (await entries(request)).filter((entry) => entry && typeof entry.message === 'string'
    && (entry.message.length > 280 || entry.name === name && entry.message === message));
  expect(kept.length).toBe(0);
});

// The quality set takes 280 characters through the API; here a guest signs them on the page.
// Brief: "a message may be at most 280 characters (exactly 280 is fine)"
test('a message of exactly 280 characters signed on the page is taken', async ({ page, request }) => {
  await open(page);
  const name = unique('Xenia');
  const start = unique('Just fits');
  const message = start + 'k'.repeat(280 - start.length);
  await signed(page, name, message);
  const found = named(await entries(request), name);
  expect(found.length).toBe(1);
  expect(found[0].message).toBe(message);
});

// Characters that markup and storage like to rewrite: an ampersand, quotes, an apostrophe, a heart, accents and an
// emoji, shown as typed after a reload (so as the server kept them).
// Brief: "A message is shown exactly as it was typed"
test('a message with ampersands, quotes and other characters is shown exactly as typed', async ({ page }) => {
  await open(page);
  const name = unique('Yusuf');
  const message = `Tom & Jerry's "cabin" <3 café, crème brûlée ☕ ${unique('fin')}`;
  await signed(page, name, message);
  await reload(page);
  await expect(shown(page, message).first()).toBeVisible(QUICK);
});

// The hidden set reads the order after a reload; here it is read at once, as the entry is added.
// Brief: "Signing adds the entry to the list on the page at once. Every entry shows the guest's name and their message,
// the newest entry at the top."
test('an entry signed on the page goes to the top at once, before any reload', async ({ page }) => {
  await open(page);
  const first = unique('Zofia');
  const second = unique('Amir');
  await signed(page, first, 'First to sign today.');
  await signed(page, second, 'Second to sign today.');
  await expect.poll(async () => {
    const [a, b] = await positions(page, [first, second]);
    return a >= 0 && b >= 0 && b < a;
  }, { ...QUICK, message: `${second} is above ${first} without a reload` }).toBe(true);
});

// The hidden set orders two entries; here five are added one after another, as fast as the service takes them.
// Brief: "`GET /api/entries` answers with an array of entries, newest first"
test('the API lists five entries added in quick succession newest first', async ({ request }) => {
  const names = Array.from({ length: 5 }, () => unique('Batch'));
  for (const name of names) {
    expect((await request.post('/api/entries', { data: { name, message: 'In a hurry.' } })).status()).toBe(201);
  }
  const listed = (await entries(request)).map((entry) => entry && entry.name).filter((name) => names.includes(name));
  expect(listed).toEqual([...names].reverse());
});
