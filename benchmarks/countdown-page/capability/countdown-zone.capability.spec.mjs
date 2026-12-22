// Capability tests for the countdown-page benchmark (combined plan 2026-12-22, item 6): this file in a time zone ahead
// of UTC, where the morning's date is a day past UTC's. See `countdown.capability.spec.mjs`.
import { test, expect } from '@playwright/test';
import { addedEntry, daysOf, entryText, open, unique } from './countdown.mjs';

test.use({ timezoneId: 'Asia/Tokyo' });

// At 08:30 on 11 March in Tokyo it is still 10 March in UTC; a page taking today from UTC counts a day too many.
// Brief: "The numbers have to be right on whatever day we open the page, not the day we added the entry."
test('the day is the day where the page is opened, not the day in UTC', async ({ page }) => {
  await open(page, '2027-03-10T23:30:00Z');
  const now = unique('Bake sale');
  const next = unique('Haircut');
  const later = unique('Recital');
  await addedEntry(page, now, '2027-03-11');
  await addedEntry(page, next, '2027-03-12');
  await addedEntry(page, later, '2027-03-22');
  await expect.poll(() => entryText(page, now)).toMatch(/\btoday\b/i);
  await expect.poll(() => entryText(page, next)).toMatch(/\btomorrow\b/i);
  await expect.poll(() => daysOf(page, later)).toBe(11);
});
