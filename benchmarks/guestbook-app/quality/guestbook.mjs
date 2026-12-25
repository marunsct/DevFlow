// How the guestbook tests use the page and its service (first contact, held out). The same file is in `hidden/` and
// `quality/`.
//
// The brief names everything the tests use: the fields labelled "Name" and "Message" (found by their accessible label,
// exactly), the button "Sign the guestbook", the page at `/`, and the JSON routes `GET /api/entries` and
// `POST /api/entries` with their fields and status codes. The service is started by `scripts/bench/score.py` (`sh
// start.sh` with `PORT` and `DATA_DIR`); every test signs with names of its own, so they share it. An entry on the page
// is text the page shows outside a live region that holds no control and no list item (an "Added ..." or "Thanks, ..."
// announcement for a screen reader is never taken for an entry, and a list of entries that is itself live is the list); the order of entries is where each name first sits in that text.
// A part the rig cannot find throws "rig could not find ...", within a few seconds.
// It has no `.spec` in its name, so the runner reads no test from it.
import { expect } from '@playwright/test';

export const QUICK = { timeout: 5000 };

// Consonants only, so a name's tail never spells a word of the page.
const LETTERS = 'bcdfghjklmnpqrstvxz';
export const unique = (word) =>
  `${word} ${Array.from({ length: 7 }, () => LETTERS[Math.floor(Math.random() * LETTERS.length)]).join('')}`;

export const field = (page, label) => page.getByLabel(label, { exact: true }).first();
export const signButton = (page) => page.getByRole('button', { name: /sign the guestbook/i }).first();

export async function open(page) {
  await page.goto('/');
  await page.waitForLoadState('networkidle');
  for (const [what, locator] of [['a field labelled "Name"', field(page, 'Name')],
    ['a field labelled "Message"', field(page, 'Message')], ['the button "Sign the guestbook"', signButton(page)]]) {
    try {
      await locator.waitFor({ state: 'visible', timeout: 5000 });
    } catch {
      throw new Error(`rig could not find ${what}`);
    }
  }
}

export async function reload(page) {
  await page.reload();
  await page.waitForLoadState('networkidle');
}

export async function sign(page, name, message) {
  await field(page, 'Name').fill(name, QUICK);
  await field(page, 'Message').fill(message, QUICK);
  await signButton(page).click(QUICK);
}

const ANNOUNCEMENT = '(@aria-live and @aria-live!="off") or @role="status" or @role="alert" or @role="log"';
const NOT_ANNOUNCED = `xpath=//*[not(ancestor-or-self::*[${ANNOUNCEMENT}][not(.//button or .//input or .//textarea `
  + 'or .//select or .//a[@href] or .//li or .//*[@role="listitem"])])]';

export const shown = (page, text) => page.getByText(text).and(page.locator(NOT_ANNOUNCED)).filter({ visible: true });

export async function signed(page, name, message) {
  await sign(page, name, message);
  await expect(shown(page, name).first(), `the entry of ${name} is shown`).toBeVisible(QUICK);
}

// Where each text first sits in the page's text outside announcements; -1 when it is not there.
export function positions(page, texts) {
  return page.evaluate(({ texts, announcement }) => {
    const parts = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const parent = walker.currentNode.parentElement;
      if (!parent || parent.closest('script, style, template, textarea')) continue;
      const region = parent.closest(announcement);
      if (region && !region.querySelector('button, input, textarea, select, a[href], li, [role=listitem]')) continue;
      if (parent.checkVisibility && !parent.checkVisibility()) continue;
      parts.push(walker.currentNode.textContent);
    }
    const text = parts.join('\n');
    return texts.map((t) => text.indexOf(t));
  }, { texts, announcement: '[aria-live]:not([aria-live="off"]), [role=status], [role=alert], [role=log]' });
}

export async function entries(request) {
  const answer = await request.get('/api/entries');
  expect(answer.status(), 'GET /api/entries answers 200').toBe(200);
  const body = await answer.json();
  expect(Array.isArray(body), 'GET /api/entries answers an array').toBe(true);
  return body;
}

export const named = (list, name) => list.filter((entry) => entry && entry.name === name);
