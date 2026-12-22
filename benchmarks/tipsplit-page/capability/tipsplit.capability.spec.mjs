// Capability tests for the tipsplit-page benchmark (combined plan 2026-12-22, item 6), written from brief.md alone and
// never shown to the harness. Each test holds one rule the brief states in one sentence that the hidden and quality
// sets do not check, and quotes it. Proven both ways by `scripts/bench/check_added_tests.py tipsplit-page`
// (`capability-breaks.json`). The page is used through `tipsplit.mjs`, the hidden set's own helper, unchanged.
import { test, expect } from '@playwright/test';
import { QUICK, expectEmptyResults, expectMessage, field, open, set, showsAmount, textOf } from './tipsplit.mjs';

test.use({ actionTimeout: 4000 });

// As `expectAmounts` in `tipsplit.mjs`, with digits grouped in thousands allowed (1,185,185,185.32), since the brief
// leaves grouping open and these tests use amounts of 1000 and more.
const ungrouped = (text) => text.replace(/(\d)[,\s\u00a0\u202f'](?=\d{3}(?!\d))/g, '$1');
async function expectAmounts(page, amounts) {
  for (const [id, amount] of Object.entries(amounts)) {
    await expect.poll(async () => showsAmount(ungrouped(await textOf(page, id)), amount),
      { ...QUICK, message: `#${id} shows ${amount}` }).toBe(true);
  }
}

// Amounts in whole cents, so the expected value is worked out without any float error of its own.
const cents = (text) => Math.round(Number(text) * 100);
const written = (value) => `${Math.floor(value / 100)}.${String(value % 100).padStart(2, '0')}`;

// Every bill and tip below gives a tip of whole cents (the brief leaves a fraction of a cent open).
// Brief: "The tip is the bill times the tip percentage, the total is the bill plus the tip"
test('the tip and the total are worked out exactly for many bills and tips', async ({ page }) => {
  await open(page);
  await set(page, 'People', '1');
  for (const [bill, tip] of [['33', '18'], ['7.40', '25'], ['250.50', '20'], ['0.10', '50'], ['1234.56', '25'],
    ['0.35', '20'], ['19.99', '100'], ['48', '12'], ['86.20', '5']]) {
    await set(page, 'Bill', bill);
    await set(page, 'Tip %', tip);
    const tipCents = (cents(bill) * Number(tip)) / 100;
    await expectAmounts(page, { tip: written(tipCents), total: written(cents(bill) + tipCents) });
  }
});

// Shares that come out exact must not gain a cent from the float error of the division (2.20 / 2 is 1.1000000000000001
// in floating point); the others go up to the next cent, never to the nearest.
// Brief: "Each person's share is rounded up to the next cent, so nobody is short"
test('each share is the total divided by the people, rounded up to the next cent, for many splits', async ({ page }) => {
  await open(page);
  for (const [bill, tip, people] of [['1.10', '0', '1'], ['2.20', '0', '2'], ['9.99', '0', '9'], ['10', '0', '3'],
    ['100', '0', '7'], ['20', '0', '6'], ['0.10', '0', '3'], ['80', '10', '3'], ['33.33', '0', '2'],
    ['45', '20', '4'], ['0.57', '0', '1']]) {
    await set(page, 'Bill', bill);
    await set(page, 'Tip %', tip);
    await set(page, 'People', people);
    const total = cents(bill) + (cents(bill) * Number(tip)) / 100;
    await expectAmounts(page, { each: written(Math.ceil(total / Number(people))) });
  }
});

// Only a bill that is empty or below zero is refused, so a bill of 0 is taken.
// Brief: "If the bill is empty or below zero"
test('a bill of 0 is taken, since only a bill below zero is refused', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '0');
  await set(page, 'People', '2');
  await expectAmounts(page, { tip: '0.00', total: '0.00', each: '0.00' });
});

// The quality set refuses 0 and 2.5; here People is emptied, and then below zero.
// Brief: "or "People" is not a whole number of at least 1, the three results are left empty and a short message says
// what is wrong"
test('an empty or negative number of people leaves the results empty and says what is wrong', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '60');
  await expectAmounts(page, { total: '69.00' });
  await set(page, 'People', '');
  await expectEmptyResults(page);
  await expectMessage(page);
  await set(page, 'People', '2');
  await expectAmounts(page, { each: '34.50' });
  await set(page, 'People', '-2');
  await expectEmptyResults(page);
  await expectMessage(page);
});

// The hidden set types only the bill key by key; here the tip and the number of people are typed, never leaving the
// field.
// Brief: "The results change while I type; there is no button to press."
test('the results follow Tip % and People while they are typed', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '50');
  await expectAmounts(page, { total: '57.50' });
  await field(page, 'Tip %').fill('');
  await field(page, 'Tip %').pressSequentially('2');
  await expectAmounts(page, { tip: '1.00', total: '51.00' });
  await field(page, 'Tip %').pressSequentially('0');
  await expectAmounts(page, { tip: '10.00', total: '60.00', each: '60.00' });
  await field(page, 'People').fill('');
  await field(page, 'People').pressSequentially('4');
  await expectAmounts(page, { each: '15.00' });
});

// The hidden set checks a bill of 100; a large bill makes long numbers that still must not push the page sideways.
// Brief: "it must fit a narrow screen (375 pixels wide) without scrolling sideways"
test('a large bill still fits a 375 pixel wide screen', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await open(page);
  await set(page, 'Bill', '987654321.10');
  await set(page, 'Tip %', '20');
  await set(page, 'People', '3');
  await expectAmounts(page, { tip: '197530864.22', total: '1185185185.32' });
  const wide = await page.evaluate(() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth));
  expect(wide).toBeLessThanOrEqual(376);
});
