// Quality tests for the countdown-page benchmark (held out): the brief held to its edges, scored apart from the hidden
// tests. The page is used as in the hidden tests (`countdown.mjs`); this file in UTC.
import { test, expect } from '@playwright/test';
import { addedEntry, daysOf, entryText, open, shown, unique } from './countdown.mjs';

test.use({ timezoneId: 'UTC' });

test('the count runs across the end of a year', async ({ page }) => {
  await open(page, '2026-12-30T12:00:00Z');
  const name = unique('New year trip');
  await addedEntry(page, name, '2027-01-02');
  await expect.poll(() => daysOf(page, name)).toBe(3);
});

test('the time of day does not change the count', async ({ page }) => {
  await open(page, '2027-03-10T23:30:00Z');
  const soon = unique('Fair');
  const later = unique('Show');
  await addedEntry(page, soon, '2027-03-11');
  await addedEntry(page, later, '2027-03-22');
  await expect.poll(() => entryText(page, soon)).toMatch(/\btomorrow\b/i);
  await expect.poll(() => daysOf(page, later)).toBe(12);
  await open(page, '2027-03-10T00:30:00Z');
  await expect.poll(() => daysOf(page, later)).toBe(12);
  await expect.poll(() => entryText(page, soon)).toMatch(/\btomorrow\b/i);
});

test('an entry marked every year says today on its day, not in a year', async ({ page }) => {
  await open(page);
  const name = unique('Birthday Pt');
  await addedEntry(page, name, '2018-03-10', { yearly: true });
  await expect.poll(() => entryText(page, name)).toMatch(/\btoday\b/i);
});

test('a name is shown as it was typed, never read as part of the page', async ({ page }) => {
  await open(page);
  const name = `<b>Tom & Jerry</b> ${unique('Film')}`;
  await addedEntry(page, name, '2027-03-31');
  await expect(page.locator('b', { hasText: 'Tom & Jerry' })).toHaveCount(0);
  await expect(shown(page, name).first()).toBeVisible();
});
