// Quality tests for the fullstack-reading-list benchmark (held out): the brief held to its edges. Run by the scorer
// beside the hidden tests, never shown to the harness; the page is used through `reading.mjs`, as in the hidden tests.
import { test, expect } from '@playwright/test';
import {
  FINISHED, READING, WANT, addBook, addedBook, chooseFilter, movedTo, open, reload, shown, unique,
} from './reading.mjs';

test('markup in a title is shown as text and never run', async ({ page }) => {
  const title = `<img src=x onerror="window.__ran=1"><b>${unique('Bold')}</b>`;
  await open(page);
  await addedBook(page, title);
  await reload(page);
  await expect(shown(page, title).first()).toBeVisible();
  expect(await page.evaluate(() => window.__ran)).toBeUndefined();
});

test('a title in any script is kept as written', async ({ page }) => {
  const title = unique('Café ☕ 吾輩は猫である');
  await open(page);
  await addedBook(page, title, 'Natsume Sōseki');
  await reload(page);
  await expect(shown(page, title).first()).toBeVisible();
});

test('a title of only spaces is not added', async ({ page }) => {
  const author = unique('Blank');
  await open(page);
  await addBook(page, '    ', author);
  await page.waitForTimeout(1500);
  await reload(page);
  await expect(shown(page, author)).toHaveCount(0);
});

test('on a phone-sized screen the page needs no sideways scrolling', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  await open(page);
  await addedBook(page, unique('The Remains of the Day, a novel by'), 'Kazuo Ishiguro');
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test('filtering to want to read leaves out the books being read and the finished ones', async ({ page }) => {
  const want = unique('Kim');
  const reading = unique('Hamlet');
  const done = unique('Walden');
  await open(page);
  for (const title of [want, reading, done]) await addedBook(page, title);
  await movedTo(page, reading, READING);
  await movedTo(page, done, FINISHED);
  await chooseFilter(page, WANT, [want, reading, done]);
  await expect(shown(page, want).first()).toBeVisible();
  await expect(shown(page, reading)).toHaveCount(0);
  await expect(shown(page, done)).toHaveCount(0);
});
