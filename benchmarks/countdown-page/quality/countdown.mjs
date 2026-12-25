// How the countdown tests use a page whose brief names no label, control or layout (held out, customer brief).
//
// The brief says what a person does - type what the day is, pick its date, mark it as every year, add it, remove it -
// and what each entry shows: its name, its date and how many days are left ("in 12 days", "today", "tomorrow", "5 days
// ago"). So each part is found the way a person finds it, never by one spelling:
// - the name: the text field whose label, placeholder, name or id says name, what, event, title, occasion, ... else
//   the only text field that is not the date's;
// - the date: the date field (`type=date`), else the text field whose words say date, when or day; filled as
//   `YYYY-MM-DD`, the form a date field takes, or in the order a text field says it wants (`DD/MM/YYYY`, ...);
// - every year: the checkbox, switch, radio or select option whose words say year, annual, repeat or recurring;
// - adding: the button saying add, save, create or submit (or a lone `+`, OK or Go), else Enter in the name field;
// - an entry: the nearest element around its name that holds a control of its own (its remove control); a live
//   region announcing "Added X" or "Removed X" is never taken for an entry;
// - the days an entry shows: "today" 0, "tomorrow" 1, "yesterday" -1, "in N days" or "N days left/to go" N,
//   "N days ago" -N, read from the entry's text with its dates taken out;
// - the order: where each entry's name sits in the page.
// The clock is the test's: the page is opened at a fixed moment (`page.clock`) in a fixed time zone. A part the rig
// cannot find throws "rig could not find ...", naming what it looked for.
// It has no `.spec` in its name, so the runner reads no test from it.
import { expect } from '@playwright/test';

export const NOW = '2027-03-10T12:00:00Z'; // a Wednesday, at noon in the test's time zone (UTC)

// Letters with no vowel, so a name never spells a day word ("today", "ago") and holds no digit.
const LETTERS = 'bcdfghjklmnpqrstvxz';
export const unique = (word) =>
  `${word} ${Array.from({ length: 6 }, () => LETTERS[Math.floor(Math.random() * LETTERS.length)]).join('')}`;

// Whole days from one calendar date to another (YYYY-MM-DD), the way a person counts them.
export const daysBetween = (from, to) => Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86400000);

const accepted = new WeakSet();

export async function open(page, now = NOW) {
  if (!accepted.has(page)) {
    page.on('dialog', (dialog) => dialog.accept());
    accepted.add(page);
  }
  await page.clock.setFixedTime(new Date(now));
  await page.goto('/');
  await page.waitForLoadState('networkidle');
}

export async function reopen(page, now = NOW) {
  await page.clock.setFixedTime(new Date(now));
  await page.reload();
  await page.waitForLoadState('networkidle');
}

// An announcement is not an entry: a page may say "Added X" or "Removed X" in a live region (a status, alert or log
// role, or `aria-live`) for a screen reader. Text in such a region holding no control of its own is never where an
// entry is shown; a list that is itself a live region holds its entries' controls, so it still counts.
const ANNOUNCEMENT = '(@aria-live and @aria-live!="off") or @role="status" or @role="alert" or @role="log"';
const CONTROL = './/button or .//*[@role="button"] or .//input or .//select or .//a[@href] or .//li '
  + 'or .//*[@role="listitem"]';
const NOT_ANNOUNCED = `xpath=//*[not(ancestor-or-self::*[${ANNOUNCEMENT}][not(${CONTROL})])]`;

export const shown = (page, text) =>
  page.getByText(text, { exact: false }).and(page.locator(NOT_ANNOUNCED)).filter({ visible: true });

// Marks the page's fields: data-bench-field="name" | "date" | "yearly" on the controls found, in the page.
async function markFields(page) {
  return page.evaluate(() => {
    document.querySelectorAll('[data-bench-field]').forEach((node) => node.removeAttribute('data-bench-field'));
    const visible = (node) => (!node.checkVisibility || node.checkVisibility()) && !node.disabled;
    const words = (node) => {
      const parts = [node.getAttribute('aria-label'), node.placeholder, node.name, node.id, node.title];
      for (const id of (node.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean)) {
        parts.push(document.getElementById(id)?.innerText);
      }
      if (node.labels) for (const label of node.labels) parts.push(label.innerText);
      const near = node.closest('label');
      if (near) parts.push(near.innerText);
      return parts.filter(Boolean).join(' ');
    };
    const TEXT = 'input:not([type]), input[type=text], input[type=search], textarea';
    const texts = [...document.querySelectorAll(TEXT)].filter(visible);
    const typedDates = [...document.querySelectorAll('input[type=date], input[type=datetime-local]')].filter(visible);
    const saysDate = (node) => /date|when|\bday\b|yyyy|dd|mm/i.test(words(node));
    const saysName = (node) => /name|what|event|title|occasion|label|description|thing|countdown|celebrat|happen/i.test(words(node));
    const date = typedDates[0] || texts.find((node) => saysDate(node) && !saysName(node));
    const others = texts.filter((node) => node !== date);
    const name = others.find(saysName) || (others.length === 1 ? others[0] : null);
    if (name) name.setAttribute('data-bench-field', 'name');
    if (date) date.setAttribute('data-bench-field', 'date');
    const YEARLY = /year|annual|repeat|recurr|every/i;
    const choices = [...document.querySelectorAll('input[type=checkbox], input[type=radio], [role=switch], [role=checkbox]')]
      .filter((node) => YEARLY.test(words(node) || node.innerText || node.value || ''));
    let yearly = choices[0] ? { kind: 'check' } : null;
    if (choices[0]) choices[0].setAttribute('data-bench-field', 'yearly');
    if (!yearly) {
      for (const select of [...document.querySelectorAll('select')].filter(visible)) {
        const index = [...select.options].findIndex((option) => YEARLY.test(option.text));
        if (index >= 0) {
          select.setAttribute('data-bench-field', 'yearly');
          yearly = { kind: 'select', index };
          break;
        }
      }
    }
    // A text date field saying its own order (`DD/MM/YYYY`, `MM-DD-YYYY`) is typed that way; else as `YYYY-MM-DD`.
    const order = date && date.type !== 'date' && date.type !== 'datetime-local'
      ? (words(date).match(/\b(dd|mm)([./-])(dd|mm)\2yyyy\b/i) || null) : null;
    return {
      name: !!name, date: date ? date.type || 'text' : null, yearly,
      order: order ? { first: order[1].toLowerCase(), separator: order[2] } : null,
      seen: [...texts, ...typedDates].map((node) => `${node.tagName.toLowerCase()}[type=${node.type}] "${words(node)}"`),
    };
  });
}

// Types an entry in and adds it: name and date (either may be left out), and every year when asked.
export async function addEntry(page, name, date, { yearly = false } = {}) {
  const found = await markFields(page);
  if (!found.name) throw new Error(`rig could not find a field for the name among ${JSON.stringify(found.seen)}`);
  if (!found.date) throw new Error(`rig could not find a field for the date among ${JSON.stringify(found.seen)}`);
  if (name !== undefined) await page.locator('[data-bench-field=name]').fill(name);
  if (date !== undefined) {
    const [y, m, d] = date.split('-');
    const value = found.date === 'datetime-local' ? `${date}T00:00`
      : found.order ? (found.order.first === 'dd' ? [d, m, y] : [m, d, y]).join(found.order.separator) : date;
    await page.locator('[data-bench-field=date]').fill(value);
  }
  if (yearly) {
    if (!found.yearly) throw new Error('rig could not find a control marking an entry as every year (a checkbox, switch, radio or option saying year, annual, repeat or recurring)');
    const control = page.locator('[data-bench-field=yearly]');
    if (found.yearly.kind === 'select') await control.selectOption({ index: found.yearly.index });
    else if ((await control.getAttribute('role')) && !(await control.evaluate((n) => n.matches('input')))) await control.click();
    else await control.check({ force: true });
  }
  const add = page.getByRole('button',
    { name: /\badd\b|\bsave\b|\bcreate\b|^\s*\+\s*$|\bstart\b|\bcount ?down\b|\bsubmit\b|^\s*(ok|go)\s*$/i })
    .filter({ visible: true }).first();
  if (await add.count()) await add.click();
  else await page.locator('[data-bench-field=name]').press('Enter');
}

export async function addedEntry(page, name, date, options) {
  await addEntry(page, name, date, options);
  await expect(shown(page, name).first(), `the entry "${name}" is shown`).toBeVisible();
}

// The entry: the nearest element around its name that holds a control of its own.
export const entryOf = (page, name) =>
  shown(page, name).first().locator(
    'xpath=ancestor-or-self::*[.//button or .//*[@role="button"] or .//input[@type="checkbox"] or .//a[@href]][1]');

// The entry's own text, its name and every date in it taken out.
export async function entryText(page, name) {
  const text = await entryOf(page, name).innerText();
  return text.split(name).join(' ');
}

// The days an entry shows: today 0, tomorrow 1, yesterday -1, in N days N, N days ago -N; null when it shows none.
export function readDays(raw) {
  const text = raw
    .replace(/\d{4}-\d{1,2}-\d{1,2}/g, ' ')
    .replace(/\d{1,2}[./]\d{1,2}[./]\d{2,4}/g, ' ')
    .replace(/(\d)[,  ](?=\d{3}\b)/g, '$1');
  if (/\btoday\b/i.test(text)) return 0;
  if (/\btomorrow\b/i.test(text)) return 1;
  if (/\byesterday\b/i.test(text)) return -1;
  let match = text.match(/(\d+)\s*(?:more\s+)?days?\b([^\n\d]{0,20})/i);
  if (match) {
    const before = text.slice(Math.max(0, match.index - 25), match.index);
    const past = /\bago\b|passed|\bsince\b|\bpast\b|\bwas\b/i.test(match[2]) || /passed|\bsince\b|\bwas\b|\bago\b/i.test(before);
    return past ? -Number(match[1]) : Number(match[1]);
  }
  match = text.match(/days?\s*(left|to go|remaining|until|away|ago|since)\s*:?\s*(\d+)/i);
  if (match) return /ago|since/i.test(match[1]) ? -Number(match[2]) : Number(match[2]);
  return null;
}

export async function daysOf(page, name) {
  const days = readDays(await entryText(page, name));
  if (days === null) {
    throw new Error(`rig could not find how many days "${name}" shows in ${JSON.stringify(await entryText(page, name))}`);
  }
  return days;
}

// Whether a text shows a calendar date in any usual way: 2027-03-22, 22/03/2027, 3/22/2027, 22 Mar, March 22, ...
export function showsDate(text, iso) {
  const [year, month, day] = iso.split('-').map(Number);
  const names = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'][month - 1];
  const pad = (n) => String(n).padStart(2, '0');
  const forms = [
    iso, `${pad(day)}/${pad(month)}/${year}`, `${day}/${month}/${year}`, `${pad(month)}/${pad(day)}/${year}`,
    `${month}/${day}/${year}`, `${pad(day)}.${pad(month)}.${year}`, `${day}.${month}.${year}`,
  ];
  if (forms.some((form) => text.includes(form))) return true;
  return new RegExp(`\\b${day}(st|nd|rd|th)?\\.?\\s+${names}|${names}[a-z]*\\.?\\s+${day}\\b`, 'i').test(text);
}

// The names in the order the page shows them, top to bottom.
export function orderOf(page, names) {
  return page.evaluate((names) => {
    const where = new Map();
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const announced = (element) => {
      const region = element.closest('[aria-live]:not([aria-live="off"]), [role=status], [role=alert], [role=log]');
      return !!region && !region.querySelector('button, [role=button], input, select, a[href], li, [role=listitem]');
    };
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const parent = node.parentElement;
      if (!parent || (parent.checkVisibility && !parent.checkVisibility()) || announced(parent)) continue;
      for (const name of names) if (!where.has(name) && (node.textContent || '').includes(name)) where.set(name, node);
    }
    const missing = names.filter((name) => !where.has(name));
    if (missing.length) return { missing };
    return {
      order: [...names].sort((a, b) =>
        where.get(a).compareDocumentPosition(where.get(b)) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1),
    };
  }, names).then((found) => {
    if (found.missing) throw new Error(`rig could not find the entries ${JSON.stringify(found.missing)} on the page`);
    return found.order;
  });
}

// Removes an entry with its own control: the one saying remove, delete, a cross or a bin, else its only button.
export async function removeEntry(page, name) {
  const entry = entryOf(page, name);
  const named = entry.getByRole('button', { name: /remove|delete|\bdel\b|×|✕|✖|❌|🗑|trash|\bbin\b|discard|^\s*x\s*$/i })
    .filter({ visible: true });
  if (await named.count()) return named.first().click();
  const buttons = entry.locator('button, [role=button]').filter({ visible: true });
  if ((await buttons.count()) === 1) return buttons.first().click();
  throw new Error(`rig could not find a control removing "${name}" in its entry`);
}
