// Quality tests for the tipsplit-page benchmark (first contact, held out): the brief's stated rules at their edges.
// Run by the scorer beside the hidden tests, never shown to the harness; the page is used through `tipsplit.mjs`.
import { test } from '@playwright/test';
import { expectAmounts, expectEmptyResults, expectMessage, open, set } from './tipsplit.mjs';

test.use({ actionTimeout: 4000 });

// "If the bill is empty ... the three results are left empty and a short message says what is wrong, in an element
// with the id `message`."
test('an empty bill leaves the results empty and says what is wrong', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '100');
  await expectAmounts(page, { total: '115.00' });
  await set(page, 'Bill', '');
  await expectEmptyResults(page);
  await expectMessage(page);
});

// "If the bill is ... below zero, the tip is below zero ... the three results are left empty and a short message says
// what is wrong"
test('a bill or a tip below zero leaves the results empty and says what is wrong', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '-20');
  await expectEmptyResults(page);
  await expectMessage(page);
  await set(page, 'Bill', '20');
  await set(page, 'Tip %', '-5');
  await expectEmptyResults(page);
  await expectMessage(page);
});

// "or "People" is not a whole number of at least 1, the three results are left empty and a short message says what
// is wrong"
test('zero people leaves the results empty and says what is wrong', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '60');
  await set(page, 'People', '0');
  await expectEmptyResults(page);
  await expectMessage(page);
});

// "or "People" is not a whole number of at least 1, the three results are left empty"
test('a number of people that is not whole leaves the results empty and says what is wrong', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '60');
  await set(page, 'People', '2.5');
  await expectEmptyResults(page);
  await expectMessage(page);
});

// "A bill with cents, like 12.5, is fine, and a tip of 0 is fine too."
test('a tip of 0 is fine', async ({ page }) => {
  await open(page);
  await set(page, 'Bill', '90');
  await set(page, 'Tip %', '0');
  await set(page, 'People', '3');
  await expectAmounts(page, { tip: '0.00', total: '90.00', each: '30.00' });
});
