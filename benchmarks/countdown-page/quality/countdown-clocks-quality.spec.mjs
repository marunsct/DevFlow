// Quality tests for the countdown-page benchmark (held out): the brief held to its edges, scored apart from the hidden
// tests. The page is used as in the hidden tests (`countdown.mjs`); this file where the clocks change.
import { test, expect } from '@playwright/test';
import { addedEntry, daysOf, open, unique } from './countdown.mjs';

test.use({ timezoneId: 'Europe/Berlin' });

test('a week across the night the clocks go forward is seven days', async ({ page }) => {
  await open(page, '2027-03-27T10:00:00Z');
  const name = unique('Grandpa visit');
  await addedEntry(page, name, '2027-04-03');
  await expect.poll(() => daysOf(page, name)).toBe(7);
});
