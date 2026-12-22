// Capability tests for the bookmarks benchmarks (combined plan 2026-12-22, item 6), written from brief.md alone.
// Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check, and
// quotes that sentence. Proven both ways by `scripts/bench/check_added_tests.py fullstack-bookmarks`
// (capability-breaks.json). Scored apart from the hidden tests; never shown to the harness. Tests share one service,
// so each uses its own unique titles and tags.
import { test, expect } from '@playwright/test';

const unique = (word) => `${word} ${Math.random().toString(36).slice(2, 8)}`;
const item = (page, title) => page.getByRole('listitem').filter({ hasText: title });
const listed = async (request) => (await request.get('/api/bookmarks')).json();

async function save(page, title, url, tag = '') {
  await page.getByLabel('Title', { exact: true }).fill(title);
  await page.getByLabel('URL', { exact: true }).fill(url);
  await page.getByLabel('Tag', { exact: true }).fill(tag);
  await page.getByRole('button', { name: 'Save bookmark', exact: true }).click();
  await expect(item(page, title)).toHaveCount(1);
}

// The hidden tests read only the id of a created bookmark.
// Brief: "`POST /api/bookmarks` with `{"title", "url", "tag"}` answers 201 with the bookmark"
test('the API answers a save with the bookmark as saved', async ({ request }) => {
  const title = unique('Answered');
  const response = await request.post('/api/bookmarks', { data: { title, url: 'https://answer.example/x', tag: 'reply' } });
  expect(response.status()).toBe(201);
  const body = await response.json();
  expect(body.id).toBeDefined();
  expect(body.id).not.toBeNull();
  expect(body.title).toBe(title);
  expect(body.url).toBe('https://answer.example/x');
  expect(body.tag).toBe('reply');
});

// Brief: "`GET /api/bookmarks` answers 200 with an array of `{"id", "title", "url", "tag"}`"
test('the API list gives each bookmark its id, title, url and tag as saved', async ({ request }) => {
  const title = unique('Listed');
  const created = await (await request.post('/api/bookmarks',
    { data: { title, url: 'http://listed.example/page?q=1', tag: 'lists' } })).json();
  const response = await request.get('/api/bookmarks');
  expect(response.status()).toBe(200);
  const found = (await response.json()).filter((b) => b.title === title);
  expect(found).toHaveLength(1);
  expect(found[0].id).toBe(created.id);
  expect(found[0].url).toBe('http://listed.example/page?q=1');
  expect(found[0].tag).toBe('lists');
});

// The hidden API test checks only the status of a refusal; the page test checks one bad URL through the page.
// Brief: "or 400 or 422 for invalid input, storing nothing."
test('an invalid bookmark sent to the API is refused and nothing is stored', async ({ request }) => {
  const before = (await listed(request)).length;
  const marker = unique('Refused');
  for (const data of [{ title: '', url: `https://refused.example/${marker.replace(' ', '-')}`, tag: '' },
    { title: marker, url: 'refused.example/no-scheme', tag: '' }]) {
    expect([400, 422]).toContain((await request.post('/api/bookmarks', { data })).status());
  }
  const after = await listed(request);
  expect(after.length).toBe(before);
  expect(after.some((b) => b.title === marker || String(b.url).includes(marker.replace(' ', '-')))).toBe(false);
});

// Both schemes the brief names are kept; the hidden tests use only https.
// Brief: "A bookmark without a title, or whose URL does not start with `http://` or `https://`, is not saved."
test('a URL starting with http:// is saved like one starting with https://', async ({ page, request }) => {
  const title = unique('Plain http');
  await page.goto('/');
  await save(page, title, 'http://plain.example/page');
  await expect(item(page, title).getByRole('link', { name: title })).toHaveAttribute('href', 'http://plain.example/page');
  const response = await request.post('/api/bookmarks', { data: { title: unique('Api http'), url: 'http://api.example', tag: '' } });
  expect(response.status()).toBe(201);
});

// Every URL here fails to start with either prefix, though each looks like a link or contains one.
// Brief: "A bookmark without a title, or whose URL does not start with `http://` or `https://`, is not saved."
test('a URL that does not start with http:// or https:// is refused', async ({ request }) => {
  const title = unique('Scheme');
  const urls = ['ftp://files.example/a', 'javascript:alert(1)', 'mailto:someone@example.com', 'http:/one-slash.example',
    'httpx://lookalike.example', 'www.example.com/?next=https://example.com', 'https:no-slashes.example'];
  for (const url of urls) {
    const response = await request.post('/api/bookmarks', { data: { title, url, tag: '' } });
    expect([400, 422], url).toContain(response.status());
  }
  expect((await listed(request)).some((b) => b.title === title)).toBe(false);
});

// Brief: "Save a bookmark with a title, a URL and an optional tag"
test('a bookmark sent without any tag is saved', async ({ request, page }) => {
  const title = unique('Untagged');
  const response = await request.post('/api/bookmarks', { data: { title, url: 'https://untagged.example' } });
  expect(response.status()).toBe(201);
  expect((await listed(request)).some((b) => b.title === title)).toBe(true);
  await page.goto('/');
  await expect(item(page, title)).toHaveCount(1);
});

// "Exactly" that tag: a tag that merely contains or starts with the filter's text is not it.
// Brief: "A text field labelled "Filter by tag" shows only the bookmarks with exactly that tag"
test('the tag filter shows only exactly that tag, not tags that contain it', async ({ page }) => {
  const tag = unique('topic').replace(' ', '-');
  const exact = unique('Exact');
  const longer = unique('Longer');
  await page.goto('/');
  await save(page, exact, 'https://example.com/exact', tag);
  await save(page, longer, 'https://example.com/longer', `${tag}-extra`);
  await page.getByLabel('Filter by tag').fill(tag);
  await expect(item(page, exact)).toHaveCount(1);
  await expect(item(page, longer)).toHaveCount(0);
});
