// Written by the harness for the brief's own examples, then removed.
import { test, expect } from '@playwright/test';

const CASES = %s;
const TOKEN_KEYS = ['token', 'access_token', 'accessToken', 'jwt', 'id_token'];

function holds(want, got) {
  if (want === null) return got === null;
  if (typeof want === 'boolean' || typeof got === 'boolean') return want === got;
  if (Array.isArray(want)) {
    if (!Array.isArray(got)) return false;
    let at = 0;
    for (const item of want) {
      while (at < got.length && !holds(item, got[at])) at++;
      if (at >= got.length) return false;
      at++;
    }
    return true;
  }
  if (typeof want === 'object') {
    if (got === null || typeof got !== 'object' || Array.isArray(got)) return false;
    return Object.keys(want).every((key) => Object.prototype.hasOwnProperty.call(got, key) && holds(want[key], got[key]));
  }
  if (typeof want === 'number') return typeof got === 'number' && Math.abs(want - got) < 1e-9;
  return want === got;
}

function inner(body) {
  return body && typeof body === 'object' && !Array.isArray(body) ? body : {};
}

for (const c of CASES) {
  if (c.kind === 'http') {
    test(c.title, async ({ request }) => {
      let id, token;
      for (const [n, r] of c.requests.entries()) {
        if (r.path.includes('{id}') && id === undefined) test.skip(true, %s + ' no record was made before ' + r.path);
        const path = r.path.split('{id}').join(encodeURIComponent(String(id)));
        const options = { method: r.method, headers: token ? { authorization: 'Bearer ' + token } : {}, failOnStatusCode: false };
        if (r.body !== null && r.body !== undefined) options.data = r.body;
        const answer = await request.fetch(path, options);
        const text = await answer.text();
        let body;
        try { body = JSON.parse(text); } catch (error) { body = undefined; }
        const said = 'request ' + (n + 1) + ' ' + r.method + ' ' + path + ' answered ' + answer.status() + ': ' + text.slice(0, 300).replace(/\s+/g, ' ');
        if (r.status !== null && r.status !== undefined) expect(answer.status(), said).toBe(r.status);
        if (r.json !== null && r.json !== undefined) expect(holds(r.json, body), said + ' - which does not hold ' + JSON.stringify(r.json).slice(0, 300)).toBe(true);
        const found = inner(body).id !== undefined ? inner(body).id : inner(inner(body).data).id;
        if (found !== undefined && answer.status() < 300 && (r.method === 'POST' || r.method === 'PUT')) id = found;
        for (const key of TOKEN_KEYS) if (typeof inner(body)[key] === 'string') token = inner(body)[key];
      }
    });
  } else if (c.kind === 'page') {
    test(c.title, async ({ page }) => {
      await page.goto(c.open);
      // An item is found by its text once and then kept by its place: a step may take that text off it (an edit
      // field shown in place of the title), and the next step acts on the same item.
      let pinned = {};
      const items = page.getByRole('listitem');
      async function itemShowing(text) {
        if (pinned[text] === undefined) {
          await expect(items.filter({ hasText: text }).first()).toBeVisible();
          const count = await items.count();
          for (let n = 0; n < count && pinned[text] === undefined; n++) {
            if ((await items.nth(n).innerText()).includes(text)) pinned[text] = n;
          }
        }
        return items.nth(pinned[text]);
      }
      for (const s of c.steps) {
        if (s.reload) { await page.reload(); pinned = {}; continue; }
        const scope = s.in ? await itemShowing(s.in) : page;
        const control = scope.getByRole(s.role, { name: s.name, exact: true });
        if (s.fill !== undefined) await control.fill(s.fill);
        else if (s.check === true) await control.check();
        else if (s.check === false) await control.uncheck();
        else await control.click();
      }
      for (const text of c.shows) await expect(page.locator('body')).toContainText(text);
      for (const text of c.hides) await expect(page.locator('body')).not.toContainText(text);
    });
  }
}
