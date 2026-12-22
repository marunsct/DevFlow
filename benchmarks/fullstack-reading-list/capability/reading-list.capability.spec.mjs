// Capability tests for the fullstack-reading-list benchmark (held out; combined plan 2026-12-22, item 6), written from
// brief.md's prose alone. Each test holds one rule the brief states in one sentence that the hidden and quality sets
// do not check, and quotes that sentence. The page is used through `reading.mjs`, as in the hidden tests (the same
// file), so nothing the brief leaves open is pinned. Proven both ways by
// `scripts/bench/check_added_tests.py fullstack-reading-list` (capability-breaks.json). Scored apart from the hidden
// tests; never shown to the harness. Tests share one service, so each uses titles of its own.
import { test, expect } from '@playwright/test';
import {
  FINISHED, READING, WANT, addedBook, chooseFilter, finishedNumbers, itemOf, movedTo, open, reload, setStatus, shown,
  statusOf, unique,
} from './reading.mjs';

const REMOVE = { name: /remove|delete|give up|drop/i };

async function elsewhere(browser, baseURL, use) {
  const other = await browser.newContext({ baseURL });
  try {
    const page = await other.newPage();
    await open(page);
    await use(page);
  } finally {
    await other.close();
  }
}

test.beforeEach(async ({ page }) => {
  await open(page);
});

// The hidden tests take a book forward and back from finished; these six moves are every ordered pair of statuses
// (reading back to want to read, among them, is in no other test), each kept by the server.
// Brief: "any status to any other is fine."
test('a book moves between every pair of statuses, each kept after a reload', async ({ page }) => {
  const title = unique('Odyssey');
  await addedBook(page, title);
  for (const status of [READING, WANT, FINISHED, READING, FINISHED, WANT]) {
    await movedTo(page, title, status);
    await reload(page);
    await expect.poll(() => statusOf(page, title), { message: `"${title}" kept ${status}` }).toMatch(status);
  }
});

// The other sets filter to finished and to want to read; this is the third status.
// Brief: "I'd like to filter the list to show only the books with one status"
test('filtering to reading shows only the books being read', async ({ page }) => {
  const want = unique('Kim');
  const reading = unique('Hamlet');
  const done = unique('Walden');
  for (const title of [want, reading, done]) await addedBook(page, title);
  await movedTo(page, reading, READING);
  await movedTo(page, done, FINISHED);
  await chooseFilter(page, READING, [want, reading, done]);
  await expect(shown(page, reading).first()).toBeVisible();
  await expect(shown(page, want)).toHaveCount(0);
  await expect(shown(page, done)).toHaveCount(0);
});

// A filter shows only the books with its status, so a book moved to another status while it is shown leaves the list.
// Brief: "I'd like to filter the list to show only the books with one status"
test('a book moved to another status while filtered leaves the filtered list', async ({ page }) => {
  const title = unique('Candide');
  const stays = unique('Zadig');
  await addedBook(page, title);
  await addedBook(page, stays);
  await movedTo(page, title, READING);
  await movedTo(page, stays, READING);
  await chooseFilter(page, READING, [title, stays]);
  await expect(shown(page, title).first()).toBeVisible();
  await setStatus(page, title, FINISHED);
  await expect(shown(page, title)).toHaveCount(0);
  await expect(shown(page, stays).first()).toBeVisible();
});

// How many books are finished does not depend on which books a filter shows.
// Brief: "Somewhere near the top, show how many books I've finished."
test('the finished count stays the same whichever filter is shown', async ({ page }) => {
  const done = unique('Lolita');
  const waiting = unique('Shirley');
  await addedBook(page, done);
  await addedBook(page, waiting);
  await movedTo(page, done, FINISHED);
  await reload(page);
  await expect(shown(page, done).first()).toBeVisible();
  const count = await finishedNumbers(page);
  expect(count, 'a line says how many books are finished').not.toBeNull();
  await chooseFilter(page, WANT, [done, waiting]);
  await expect(shown(page, done)).toHaveCount(0);
  await expect.poll(() => finishedNumbers(page)).toEqual(count);
  await chooseFilter(page, READING, [done, waiting]);
  await expect.poll(() => finishedNumbers(page)).toEqual(count);
});

// The hidden tests carry the list and the finished count to the other computer, never a book's own status.
// Brief: "I switch between my laptop and my desktop, so the list has to live on the server, not in the browser."
test('a status set on one computer shows on the other', async ({ page, browser, baseURL }) => {
  const title = unique('Siddhartha');
  await addedBook(page, title);
  await movedTo(page, title, READING);
  await elsewhere(browser, baseURL, async (other) => {
    await expect(shown(other, title).first()).toBeVisible();
    await expect.poll(() => statusOf(other, title)).toMatch(READING);
  });
});

// Brief: "I switch between my laptop and my desktop, so the list has to live on the server, not in the browser."
test('a book removed on one computer is gone on the other', async ({ page, browser, baseURL }) => {
  const title = unique('Moby Dick');
  const kept = unique('Typee');
  await addedBook(page, title);
  await addedBook(page, kept);
  await itemOf(page, title).getByRole('button', REMOVE).first().click();
  await expect(shown(page, title)).toHaveCount(0);
  await elsewhere(browser, baseURL, async (other) => {
    await expect(shown(other, kept).first()).toBeVisible();
    await expect(shown(other, title)).toHaveCount(0);
  });
});

// The hidden test reads the author only on the page that typed it.
// Brief: "On the page I want to add a book by typing its title and, if I know it, the author."
test('the author is kept after a reload and on the other computer', async ({ page, browser, baseURL }) => {
  const title = unique('Frankenstein');
  const author = unique('Shelley');
  await addedBook(page, title, author);
  await reload(page);
  await expect(itemOf(page, title)).toContainText(author);
  await elsewhere(browser, baseURL, async (other) => {
    await expect(itemOf(other, title)).toContainText(author);
  });
});

// Brief: "I also want to remove a book I've given up on."
test('removing a book leaves every other book', async ({ page }) => {
  const first = unique('Emma');
  const middle = unique('Dracula');
  const last = unique('Pamela');
  for (const title of [first, middle, last]) await addedBook(page, title);
  await itemOf(page, middle).getByRole('button', REMOVE).first().click();
  for (const reloaded of [false, true]) {
    if (reloaded) await reload(page);
    await expect(shown(page, middle)).toHaveCount(0);
    await expect(shown(page, first).first()).toBeVisible();
    await expect(shown(page, last).first()).toBeVisible();
  }
});
