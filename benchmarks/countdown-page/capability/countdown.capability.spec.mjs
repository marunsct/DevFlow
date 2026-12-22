// Capability tests for the countdown-page benchmark (combined plan 2026-12-22, item 6), written from brief.md alone and
// never shown to the harness. Each test holds one rule the brief states in one sentence that the hidden and quality
// sets do not check, and quotes it. Proven both ways by `scripts/bench/check_added_tests.py countdown-page`
// (`capability-breaks.json`). The page is used through `countdown.mjs`, the hidden set's own helper, unchanged; every
// test opens the page at the hidden set's moment, Wednesday 10 March 2027 at noon, unless it says otherwise.
import { test, expect } from '@playwright/test';
import { addEntry, addedEntry, daysBetween, daysOf, entryText, open, orderOf, reopen, unique } from './countdown.mjs';

test.use({ timezoneId: 'UTC' });

// The hidden set orders one-off entries only; an entry marked every year sorts by its next time, not the year typed.
// Brief: "The soonest one goes at the top, whatever order we added them in."
test('an entry marked every year takes its place by its next time', async ({ page }) => {
  await open(page);
  const later = unique('Easter');
  const birthday = unique('Birthday Sm');
  const sooner = unique('Swim gala');
  await addedEntry(page, later, '2027-04-01');
  await addedEntry(page, birthday, '2015-03-20', { yearly: true });
  await addedEntry(page, sooner, '2027-03-15');
  await expect.poll(() => daysOf(page, birthday)).toBe(10);
  await expect.poll(() => orderOf(page, [later, birthday, sooner])).toEqual([sooner, birthday, later]);
});

// A page that works out an every-year entry's next time when it is added counts that day into the past once it is gone.
// Brief: "it should always count down to its next time instead of going into the past"
test('an entry marked every year moves on to the next year once its day has gone by', async ({ page }) => {
  await open(page);
  const name = unique('Birthday Kr');
  await addedEntry(page, name, '2020-03-12', { yearly: true });
  await expect.poll(() => daysOf(page, name)).toBe(2);
  await reopen(page, '2027-03-12T12:00:00Z');
  await expect.poll(() => entryText(page, name)).toMatch(/\btoday\b/i);
  await reopen(page, '2027-03-13T12:00:00Z');
  await expect.poll(() => daysOf(page, name)).toBe(daysBetween('2027-03-13', '2028-03-12'));
});

// The hidden set reopens a one-off entry; an entry marked every year must keep its mark, not only its name and date.
// Brief: "Everything should still be there when we close the browser and open the page again on the same computer"
test('an entry marked every year is still marked when the page is opened again', async ({ page, context }) => {
  await open(page);
  const name = unique('Birthday Gr');
  await addedEntry(page, name, '2016-05-01', { yearly: true });
  await expect.poll(() => daysOf(page, name)).toBe(52);
  await page.close();
  const again = await context.newPage();
  await open(again, '2027-06-01T12:00:00Z');
  await expect.poll(() => daysOf(again, name)).toBe(daysBetween('2027-06-01', '2028-05-01'));
});

// Today's entry has not gone by: a page comparing dates with the moment it is opened (noon) moves it below.
// Brief: "When its day has gone by, an entry should say how many days ago it was and move below all the ones still to come."
test('the entry for today stays above the ones gone by and comes first', async ({ page }) => {
  await open(page);
  const soon = unique('Picnic');
  const gone = unique('Carnival');
  const now = unique('Party');
  await addedEntry(page, soon, '2027-03-15');
  await addedEntry(page, gone, '2027-03-07');
  await addedEntry(page, now, '2027-03-10');
  await expect.poll(() => entryText(page, now)).toMatch(/\btoday\b/i);
  await expect.poll(() => daysOf(page, gone)).toBe(-3);
  await expect.poll(() => orderOf(page, [soon, gone, now])).toEqual([now, soon, gone]);
});

// A name of spaces only is no name; the hidden set leaves the name empty.
// Brief: "An entry needs a name and a date, so don't add one without both."
test('a name of spaces only is no name and the entry is not added', async ({ page }) => {
  await open(page);
  await addEntry(page, '    ', '2031-07-19');
  await page.waitForTimeout(800);
  expect(await page.locator('body').innerText(), 'an entry with a blank name was added').not.toMatch(/2031|\b1592\b|1,592/);
  await reopen(page);
  expect(await page.locator('body').innerText(), 'an entry with a blank name was kept').not.toMatch(/2031|\b1592\b|1,592/);
});
