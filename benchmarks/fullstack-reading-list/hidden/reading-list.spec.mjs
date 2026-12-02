// Hidden acceptance tests for the fullstack-reading-list benchmark (held out), written from brief.md's prose alone;
// never shown to the harness. The brief names no label, control or route: `reading.mjs` finds each the way a person
// would. Tests share one service, so each uses titles of its own.
import { test, expect } from '@playwright/test';
import {
  ALL, FINISHED, READING, WANT, addBook, addedBook, changedBy, chooseFilter, finishedNumbers, itemOf, movedTo, open,
  reload, shown, statusOf, unique,
} from './reading.mjs';

test.beforeEach(async ({ page }) => {
  await open(page);
});

test('adds a book with its title and author', async ({ page }) => {
  const title = unique('Dune');
  const author = unique('Herbert');
  await addedBook(page, title, author);
  await expect(itemOf(page, title)).toContainText(author);
});

test('a book needs only its title, and a new book is want to read', async ({ page }) => {
  const title = unique('Ivanhoe');
  await addedBook(page, title);
  await expect.poll(() => statusOf(page, title)).toMatch(WANT);
});

test('a book without a title is not added', async ({ page }) => {
  const author = unique('Nobody');
  await addBook(page, '', author);
  await page.waitForTimeout(1500);
  await expect(shown(page, author)).toHaveCount(0);
  await reload(page);
  await expect(shown(page, author)).toHaveCount(0);
});

test('the list is kept on the server, not in the browser', async ({ page, browser, baseURL }) => {
  const title = unique('Emma');
  await addedBook(page, title, unique('Austen'));
  const other = await browser.newContext({ baseURL });
  const elsewhere = await other.newPage();
  await open(elsewhere);
  await expect(shown(elsewhere, title).first()).toBeVisible();
  await other.close();
});

test('moves a book to reading and then to finished, kept after a reload', async ({ page }) => {
  const title = unique('Middlemarch');
  await addedBook(page, title, unique('Eliot'));
  await movedTo(page, title, READING);
  await reload(page);
  await expect.poll(() => statusOf(page, title)).toMatch(READING);
  await movedTo(page, title, FINISHED);
  await reload(page);
  await expect.poll(() => statusOf(page, title)).toMatch(FINISHED);
});

test('moves a finished book back to want to read', async ({ page }) => {
  const title = unique('Persuasion');
  await addedBook(page, title);
  await movedTo(page, title, FINISHED);
  await movedTo(page, title, WANT);
  await reload(page);
  await expect.poll(() => statusOf(page, title)).toMatch(WANT);
});

test('removes a book', async ({ page }) => {
  const title = unique('Ulysses');
  await addedBook(page, title);
  await itemOf(page, title).getByRole('button', { name: /remove|delete|give up|drop/i }).first().click();
  await expect(shown(page, title)).toHaveCount(0);
  await reload(page);
  await expect(shown(page, title)).toHaveCount(0);
});

test('filters the list by status and shows every book again', async ({ page }) => {
  const done = unique('Beloved');
  const waiting = unique('Rebecca');
  await addedBook(page, done);
  await addedBook(page, waiting);
  await movedTo(page, done, FINISHED);
  await chooseFilter(page, FINISHED, [done, waiting]);
  await expect(shown(page, done).first()).toBeVisible();
  await expect(shown(page, waiting)).toHaveCount(0);
  await chooseFilter(page, ALL, [done, waiting]);
  await expect(shown(page, waiting).first()).toBeVisible();
  await expect(shown(page, done).first()).toBeVisible();
});

test('the finished count goes up when a book is finished, after a reload and on another computer too',
  async ({ page, browser, baseURL }) => {
    const title = unique('Kidnapped');
    await addedBook(page, title);
    await reload(page);
    await expect(shown(page, title).first()).toBeVisible();
    const before = await finishedNumbers(page);
    await movedTo(page, title, FINISHED);
    await expect.poll(async () => changedBy(before, await finishedNumbers(page), 1),
      { message: 'the finished count went up by one' }).toBe(true);
    const after = await finishedNumbers(page);
    await reload(page);
    await expect.poll(() => finishedNumbers(page)).toEqual(after);
    const other = await browser.newContext({ baseURL });
    const elsewhere = await other.newPage();
    await open(elsewhere);
    await expect.poll(() => finishedNumbers(elsewhere)).toEqual(after);
    await other.close();
  });

test('the finished count goes down when a finished book is moved back', async ({ page }) => {
  const title = unique('Nostromo');
  await addedBook(page, title);
  await movedTo(page, title, FINISHED);
  await reload(page);
  await expect(shown(page, title).first()).toBeVisible();
  const before = await finishedNumbers(page);
  await movedTo(page, title, READING);
  await expect.poll(async () => changedBy(before, await finishedNumbers(page), -1),
    { message: 'the finished count went down by one' }).toBe(true);
});
