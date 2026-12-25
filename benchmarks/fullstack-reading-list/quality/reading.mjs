// How the reading-list tests use a page whose brief names no label, control or route (held out, customer brief).
//
// The brief says what a person does - type a title and an author, add the book, move it between "want to read",
// "reading" and "finished", remove it, filter by status, see how many are finished - and nothing about how the page
// shows it. So each act is found the way a person finds it: the field whose name or placeholder says "title" or
// "author"; the control that adds or saves; the book as the nearest element around its title holding a control of
// its own; a status set by whichever control the book has (a select, a radio, a button) whose words say the status;
// the filter as such a control outside the list of books (never another book's own status control); the finished
// count as the number beside the word "finished".
// A live region announcing a change ("Added X", "Removed X") for a screen reader is never taken for a book.
// It has no `.spec` in its name, so the runner reads no test from it.
import { expect } from '@playwright/test';

export const WANT = /want/i;
export const READING = /reading/i;
export const FINISHED = /finish/i;
export const ALL = /\ball\b|\bevery|\bany\b/i;

// Letters with no vowel, so a title's tail never spells a status or a control's word.
const LETTERS = 'bcdfghjklmnpqrstvxz';
export const unique = (word) =>
  `${word} ${Array.from({ length: 6 }, () => LETTERS[Math.floor(Math.random() * LETTERS.length)]).join('')}`;

export const field = (page, name) => page.getByRole('textbox', { name }).or(page.getByPlaceholder(name)).first();

export async function open(page) {
  page.on('dialog', (dialog) => dialog.accept());
  await page.goto('/');
  await page.waitForLoadState('networkidle');
}

export async function reload(page) {
  await page.reload();
  await page.waitForLoadState('networkidle');
}

// An announcement is not a book: text in a live region (a status, alert or log role, or `aria-live`) holding no control
// of its own is never where a book is shown; a list that is itself a live region holds its books' controls, so it counts.
const ANNOUNCEMENT = '(@aria-live and @aria-live!="off") or @role="status" or @role="alert" or @role="log"';
const NOT_ANNOUNCED = `xpath=//*[not(ancestor-or-self::*[${ANNOUNCEMENT}][not(.//button or .//select or .//input `
  + 'or .//*[@role="button"] or .//a[@href] or .//li or .//*[@role="listitem"])])]';

export const shown = (page, text) => page.getByText(text).and(page.locator(NOT_ANNOUNCED)).filter({ visible: true });

// Types the book in and adds it: the control named "add" or "save", else Enter in the title field.
export async function addBook(page, title, author) {
  await field(page, /title/i).fill(title);
  if (author !== undefined) await field(page, /author/i).fill(author);
  const control = page.getByRole('button', { name: /\b(add|save)\b/i }).filter({ visible: true }).first();
  if (await control.count()) await control.click();
  else await field(page, /title/i).press('Enter');
}

export async function addedBook(page, title, author) {
  await addBook(page, title, author);
  await expect(shown(page, title).first()).toBeVisible();
}

// The book: the nearest element around its title that holds a control of its own.
export const itemOf = (page, title) =>
  shown(page, title).first().locator(
    'xpath=ancestor-or-self::*[.//button or .//select or .//input[@type="radio" or @type="checkbox"] or .//*[@role="button"]][1]');

// The status a book shows: its status select's choice, its checked radio, its pressed control, else its own text
// outside its controls.
export function statusOf(page, title) {
  return itemOf(page, title).evaluate((element) => {
    const words = /want|reading|finish/i;
    for (const select of element.querySelectorAll('select')) {
      if ([...select.options].some((option) => words.test(option.text))) return select.selectedOptions[0]?.text ?? '';
    }
    const radio = element.querySelector('input[type=radio]:checked');
    if (radio) return radio.labels?.[0]?.innerText || radio.getAttribute('aria-label') || radio.value || '';
    const pressed = element.querySelector('[aria-pressed="true"], [aria-checked="true"], [aria-selected="true"]');
    if (pressed && words.test(pressed.innerText || pressed.getAttribute('aria-label') || '')) {
      return pressed.innerText || pressed.getAttribute('aria-label');
    }
    const parts = [];
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const parent = walker.currentNode.parentElement;
      if (!parent || parent.closest('button, select, option, input, textarea, [role=button], script, style, template')) continue;
      if (parent.checkVisibility && !parent.checkVisibility()) continue;
      parts.push(walker.currentNode.textContent);
    }
    return parts.join(' ');
  });
}

// Sets a book's status with whichever control the book has for it.
export async function setStatus(page, title, status) {
  const item = itemOf(page, title);
  const selects = item.locator('select');
  for (let i = 0; i < (await selects.count()); i += 1) {
    const labels = await selects.nth(i).locator('option').allTextContents();
    const index = labels.findIndex((label) => status.test(label));
    if (index >= 0) {
      await selects.nth(i).selectOption({ index });
      return;
    }
  }
  for (const role of ['radio', 'checkbox', 'button', 'menuitem', 'tab', 'link']) {
    const control = item.getByRole(role, { name: status }).filter({ visible: true });
    if (await control.count()) {
      if (role === 'radio' || role === 'checkbox') await control.first().check();
      else await control.first().click();
      return;
    }
  }
  throw new Error(`the book "${title}" has no control for the status ${status}`);
}

export async function movedTo(page, title, status) {
  await setStatus(page, title, status);
  await expect.poll(() => statusOf(page, title), { message: `"${title}" shows ${status}` }).toMatch(status);
}

// Chooses a filter: a control inside no book (the nearest element around a known title that holds a control) whose
// words say the status, or "all".
export async function chooseFilter(page, status, titles) {
  const found = await page.evaluate(({ source, flags, titles, all }) => {
    const wanted = new RegExp(source, flags);
    document.querySelectorAll('[data-bench-filter]').forEach((node) => node.removeAttribute('data-bench-filter'));
    const CONTROL = 'button, select, [role=button], input[type=radio], input[type=checkbox]';
    const books = [];
    const announced = (element) => {
      const region = element?.closest('[aria-live]:not([aria-live="off"]), [role=status], [role=alert], [role=log]');
      return !!region && !region.querySelector('button, select, input, [role=button], a[href], li, [role=listitem]');
    };
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      if (!titles.some((title) => (walker.currentNode.textContent || '').includes(title))) continue;
      if (announced(walker.currentNode.parentElement)) continue;
      let node = walker.currentNode.parentElement;
      while (node && node !== document.body && !node.querySelector(CONTROL)) node = node.parentElement;
      if (node && node !== document.body) books.push(node);
    }
    // Every book of the list the known ones sit in is a book too: a status select on an earlier test's book is not
    // a filter. The list is the known books' parent when it is a list, or a box holding only such books.
    const lists = books.map((book) => book.parentElement).filter((list, index) => list && list !== document.body
      && (list.matches('ul, ol, tbody, table, dl, [role=list], [role=rowgroup], [role=grid]')
          || [...list.children].every((child) => child.tagName === books[index].tagName)));
    const outsideABook = (control) => !books.some((book) => book.contains(control))
      && !lists.some((list) => list.contains(control));
    const visible = (node) => !node.checkVisibility || node.checkVisibility();
    const filterControls = [...document.querySelectorAll(
      'select, button, [role=button], [role=tab], [role=radio], input[type=radio], a[href]')]
      .filter((node) => visible(node) && outsideABook(node));
    for (const select of filterControls.filter((node) => node.tagName === 'SELECT')) {
      const options = [...select.options];
      let index = options.findIndex((option) => wanted.test(option.text));
      if (index < 0 && all) index = options.findIndex((option) => option.value === '' || option.value === 'all');
      if (index >= 0) {
        select.setAttribute('data-bench-filter', '');
        return { kind: 'select', index };
      }
    }
    const words = (node) => (node.type === 'radio'
      ? (node.labels?.[0]?.innerText || node.getAttribute('aria-label') || node.value)
      : (node.innerText || node.getAttribute('aria-label') || node.value || node.title || '')) || '';
    const control = filterControls.find((node) => node.tagName !== 'SELECT' && wanted.test(words(node)));
    if (!control) return null;
    control.setAttribute('data-bench-filter', '');
    return { kind: control.type === 'radio' ? 'check' : 'click' };
  }, { source: status.source, flags: status.flags, titles, all: status === ALL });
  if (!found) throw new Error(`the page has no filter control for ${status}`);
  const target = page.locator('[data-bench-filter]').first();
  if (found.kind === 'select') await target.selectOption({ index: found.index });
  else if (found.kind === 'check') await target.check();
  else await target.click();
}

// The numbers on the line that says how many books are finished; null when no line says so.
export function finishedNumbers(page) {
  return page.evaluate(() => {
    const lines = document.body.innerText.split('\n').map((line) => line.trim()).filter(Boolean);
    const date = /\d{4}-\d{1,2}|\d{1,2}[./]\d{1,2}[./]\d{2,4}/;
    for (let i = 0; i < lines.length; i += 1) {
      const line = lines[i];
      if (!/finish|completed/i.test(line) || date.test(line)) continue;
      const numbers = line.match(/\d+/g);
      if (numbers) return numbers.map(Number);
      for (const near of [lines[i + 1], lines[i - 1]]) if (/^\d+$/.test(near || '')) return [Number(near)];
    }
    return null;
  });
}

// Whether a number on the finished line moved by `by` (a line may also count the other statuses).
export function changedBy(before, after, by) {
  if (!after) return false;
  if (!before) return by > 0 && after.includes(by);
  return after.length === before.length && after.some((n, i) => n - before[i] === by);
}
