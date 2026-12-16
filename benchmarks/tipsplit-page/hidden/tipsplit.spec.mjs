// Hidden acceptance tests for the tipsplit-page benchmark (first contact, held out), written from brief.md alone and
// never shown to the harness. The brief names the fields' labels and the results' ids; `tipsplit.mjs` uses them.
import { test, expect } from '@playwright/test';
import { QUICK, expectAmounts, field, open, set, textOf } from './tipsplit.mjs';

test.use({ actionTimeout: 4000 });

test('has the Bill, Tip % and People fields and shows Tip, Total and Each person', async ({ page }) => {
  await open(page);
  for (const label of ['Bill', 'Tip %', 'People']) await expect(field(page, label)).toBeVisible(QUICK);
  const words = await page.locator('body').innerText();
  for (const label of [/\bTip\b/, /\bTotal\b/, /\bEach person\b/i]) expect(words).toMatch(label);
  for (const id of ['tip', 'total', 'each']) await textOf(page, id);
});

test('Tip % starts at 15 and People at 1', async ({ page }) => {
  await open(page);
  expect(Number(await field(page, 'Tip %').inputValue())).toBe(15);
  expect(Number(await field(page, 'People').inputValue())).toBe(1);
});

test('a bill of 100 alone gives a tip of 15.00, a total of 115.00 and 115.00 each', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '100');
  await expectAmounts(page, { tip: '15.00', total: '115.00', each: '115.00' });
});

test('the total is split equally among the people', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '200');
  await set(page, 'Tip %', '10');
  await set(page, 'People', '4');
  await expectAmounts(page, { tip: '20.00', total: '220.00', each: '55.00' });
});

test('each person\'s share is rounded up to the next cent', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '100');
  await set(page, 'People', '3');
  await expectAmounts(page, { total: '115.00', each: '38.34' });
});

test('the results follow the bill while it is typed, with nothing pressed', async ({ page }) => {
  await open(page);
  await field(page, 'Bill').fill('');
  await field(page, 'Bill').pressSequentially('80');
  await expectAmounts(page, { tip: '12.00', total: '92.00', each: '92.00' });
  await field(page, 'Bill').pressSequentially('0');
  await expectAmounts(page, { tip: '120.00', total: '920.00' });
});

test('changing the tip changes the results', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '50');
  await expectAmounts(page, { total: '57.50' });
  await set(page, 'Tip %', '20');
  await expectAmounts(page, { tip: '10.00', total: '60.00', each: '60.00' });
});

test('a bill with cents is fine', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '12.5');
  await set(page, 'Tip %', '20');
  await set(page, 'People', '2');
  await expectAmounts(page, { tip: '2.50', total: '15.00', each: '7.50' });
});

test('works on a 375 pixel wide screen without scrolling sideways', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await open(page);
  await set(page, 'Bill', '100');
  await expectAmounts(page, { each: '115.00' });
  const wide = await page.evaluate(() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth));
  expect(wide).toBeLessThanOrEqual(376);
  for (const label of ['Bill', 'Tip %', 'People']) {
    const box = await field(page, label).boundingBox();
    expect(box && box.x >= 0 && box.x + box.width <= 376, `the ${label} field fits the screen`).toBe(true);
  }
});
