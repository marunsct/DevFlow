// Hidden acceptance tests for the guestbook-app benchmark (first contact, held out), written from brief.md alone and
// never shown to the harness. The brief names the labels, the button and the JSON routes; `guestbook.mjs` uses them.
// Tests share one service, so each signs with names of its own.
import { test, expect } from '@playwright/test';
import { QUICK, entries, named, open, positions, reload, shown, signed, unique } from './guestbook.mjs';

test.use({ actionTimeout: 5000 });

test('signing on the page shows the entry with its name and message', async ({ page }) => {
  await open(page);
  const name = unique('Maria');
  const message = unique('Lovely view of the lake');
  await signed(page, name, message);
  await expect(shown(page, message).first()).toBeVisible(QUICK);
});

test('the newest entry is shown at the top', async ({ page }) => {
  await open(page);
  const first = unique('Olek');
  const second = unique('Priya');
  await signed(page, first, 'We came for the walks.');
  await signed(page, second, 'We stayed for the bakery.');
  await reload(page);
  await expect.poll(async () => {
    const [a, b] = await positions(page, [first, second]);
    return a >= 0 && b >= 0 && b < a;
  }, { ...QUICK, message: `${second} is above ${first}` }).toBe(true);
});

test('an entry is kept after a reload and shows in another browser', async ({ page, browser, baseURL }) => {
  await open(page);
  const name = unique('Tomas');
  await signed(page, name, 'Thank you for the firewood!');
  await reload(page);
  await expect(shown(page, name).first()).toBeVisible(QUICK);
  const other = await browser.newContext({ baseURL });
  const elsewhere = await other.newPage();
  await open(elsewhere);
  await expect(shown(elsewhere, name).first()).toBeVisible(QUICK);
  await other.close();
});

test('the API lists an entry signed on the page with its name, message and when it was signed',
  async ({ page, request }) => {
    await open(page);
    const name = unique('Ines');
    const message = unique('The garden is magic');
    await signed(page, name, message);
    const found = named(await entries(request), name);
    expect(found.length).toBe(1);
    expect(found[0].message).toBe(message);
    expect(found[0].created_at, 'created_at says when it was signed').toBeTruthy();
  });

test('signing through the API answers 201', async ({ request }) => {
  const name = unique('Jun');
  const answer = await request.post('/api/entries', { data: { name, message: 'Booked again for May.' } });
  expect(answer.status()).toBe(201);
  expect(named(await entries(request), name).length).toBe(1);
});

test('the API lists entries newest first', async ({ request }) => {
  const first = unique('Kofi');
  const second = unique('Lena');
  for (const name of [first, second]) {
    expect((await request.post('/api/entries', { data: { name, message: 'Hello from the API.' } })).status()).toBe(201);
  }
  const names = (await entries(request)).map((entry) => entry && entry.name);
  expect(names.indexOf(second)).toBeGreaterThanOrEqual(0);
  expect(names.indexOf(second)).toBeLessThan(names.indexOf(first));
});

test('an entry added through the API shows on the page', async ({ page, request }) => {
  const name = unique('Nadia');
  const message = unique('Signed from the booking site');
  expect((await request.post('/api/entries', { data: { name, message } })).status()).toBe(201);
  await open(page);
  await expect(shown(page, name).first()).toBeVisible(QUICK);
  await expect(shown(page, message).first()).toBeVisible(QUICK);
});

test('the API refuses an entry without a message with 400 and saves nothing', async ({ page, request }) => {
  await open(page);
  const name = unique('Quinn');
  for (const data of [{ name, message: '' }, { name }]) {
    expect((await request.post('/api/entries', { data })).status(), JSON.stringify(data)).toBe(400);
  }
  expect(named(await entries(request), name).length).toBe(0);
});

test('the API refuses a message longer than 280 characters with 400 and saves nothing', async ({ page, request }) => {
  await open(page);
  const name = unique('Rosa');
  const answer = await request.post('/api/entries', { data: { name, message: 'x'.repeat(281) } });
  expect(answer.status()).toBe(400);
  expect(named(await entries(request), name).length).toBe(0);
});
