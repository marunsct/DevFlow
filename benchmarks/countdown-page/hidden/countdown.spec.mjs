// Hidden acceptance tests for the countdown-page benchmark (held out), written from brief.md's prose alone; never shown
// to the harness. The brief names no label or layout: `countdown.mjs` finds each part the way a person would. Every
// test opens the page at a fixed moment, Wednesday 10 March 2027 at noon, in a browser of its own.
import { test, expect } from '@playwright/test';
import {
  NOW, addEntry, addedEntry, daysOf, entryText, open, orderOf, removeEntry, reopen, shown, showsDate, unique,
} from './countdown.mjs';

test.use({ timezoneId: 'UTC' });

test('adds an entry with its name and date and shows how many days are left', async ({ page }) => {
  await open(page);
  const name = unique('Grandma visit');
  await addedEntry(page, name, '2027-03-22');
  await expect.poll(() => daysOf(page, name)).toBe(12);
  expect(showsDate(await entryText(page, name), '2027-03-22'), await entryText(page, name)).toBe(true);
});

test('says today on the day itself and tomorrow the day before', async ({ page }) => {
  await open(page);
  const party = unique('Party');
  const trip = unique('Zoo trip');
  await addedEntry(page, party, '2027-03-10');
  await addedEntry(page, trip, '2027-03-11');
  await expect.poll(() => entryText(page, party)).toMatch(/\btoday\b/i);
  await expect.poll(() => entryText(page, trip)).toMatch(/\btomorrow\b/i);
});

test('the soonest entry is at the top whatever order they were added in', async ({ page }) => {
  await open(page);
  const far = unique('Summer');
  const near = unique('Easter');
  const middle = unique('School play');
  await addedEntry(page, far, '2027-07-20');
  await addedEntry(page, near, '2027-03-28');
  await addedEntry(page, middle, '2027-05-02');
  await expect.poll(() => orderOf(page, [far, near, middle])).toEqual([near, middle, far]);
});

test('a day gone by says how many days ago it was and goes below the ones to come', async ({ page }) => {
  await open(page);
  const gone = unique('Carnival');
  const later = unique('Holiday');
  const soon = unique('Swimming');
  await addedEntry(page, gone, '2027-03-05');
  await addedEntry(page, later, '2027-04-01');
  await addedEntry(page, soon, '2027-03-15');
  await expect.poll(() => daysOf(page, gone)).toBe(-5);
  await expect.poll(() => orderOf(page, [gone, later, soon])).toEqual([soon, later, gone]);
});

test('the numbers follow the day the page is opened, not the day the entry was added', async ({ page }) => {
  await open(page);
  const name = unique('Concert');
  await addedEntry(page, name, '2027-03-22');
  await expect.poll(() => daysOf(page, name)).toBe(12);
  await reopen(page, '2027-03-15T12:00:00Z');
  await expect.poll(() => daysOf(page, name)).toBe(7);
  await reopen(page, '2027-03-25T12:00:00Z');
  await expect.poll(() => daysOf(page, name)).toBe(-3);
});

test('an entry marked every year counts down to its next time', async ({ page }) => {
  await open(page);
  const spring = unique('Birthday Mx');
  const winter = unique('Birthday Bn');
  await addedEntry(page, spring, '2016-05-01', { yearly: true });
  await addedEntry(page, winter, '2019-02-01', { yearly: true });
  await expect.poll(() => daysOf(page, spring)).toBe(52);
  await expect.poll(() => daysOf(page, winter)).toBe(328);
});

test('removes an entry, and it stays removed after a reload', async ({ page }) => {
  await open(page);
  const keep = unique('Dentist');
  const drop = unique('Sleepover');
  await addedEntry(page, keep, '2027-04-02');
  await addedEntry(page, drop, '2027-04-03');
  await removeEntry(page, drop);
  await expect(shown(page, drop)).toHaveCount(0);
  await reopen(page);
  await expect(shown(page, keep).first()).toBeVisible();
  await expect(shown(page, drop)).toHaveCount(0);
});

test('the entries are still there when the page is opened again', async ({ page, context }) => {
  await open(page);
  const name = unique('Camping');
  await addedEntry(page, name, '2027-06-12');
  await page.close();
  const again = await context.newPage();
  await open(again);
  await expect(shown(again, name).first()).toBeVisible();
  await expect.poll(() => daysOf(again, name)).toBe(94);
});

test('an entry without a name or without a date is not added', async ({ page }) => {
  await open(page);
  const nameless = unique('Nameless');
  await addEntry(page, nameless, undefined);
  await page.waitForTimeout(800);
  await expect(shown(page, nameless)).toHaveCount(0);
  await reopen(page);
  await addEntry(page, '', '2031-07-19');
  await page.waitForTimeout(800);
  const text = await page.locator('body').innerText();
  expect(text, 'an entry with no name was added').not.toMatch(/2031|\b1592\b|1,592/);
  await reopen(page);
  await expect(shown(page, nameless)).toHaveCount(0);
  expect(await page.locator('body').innerText()).not.toMatch(/2031|\b1592\b|1,592/);
});

test('works on a narrow screen', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await open(page);
  const name = unique('Sports day');
  await addedEntry(page, name, '2027-03-20');
  await expect.poll(() => daysOf(page, name)).toBe(10);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, 'the page is wider than a narrow screen').toBeLessThanOrEqual(1);
  const box = await shown(page, name).first().boundingBox();
  expect(box && box.x >= 0 && box.x + Math.min(box.width, 40) <= 360, `the entry is on the screen: ${JSON.stringify(box)}`).toBe(true);
});
