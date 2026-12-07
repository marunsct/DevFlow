"""A locked test that no product can pass, read from its text, is named with its line before the lock.

Each check below guards one measured failure; every one of them is among `suite.tests_that_cannot_pass`, the one list
the review and each test round act on, and what it says names no product word.

- A file the harness keeps: a test read `./start.sh` and expected `/DATA_DIR/`; the start file is put back before every
  run, so the test failed on every product. A Python suite's twin stayed locked (the check knew only JavaScript) and
  the last sprint was planned again three times. A green suite was reopened for a *passing* read and QA spent three
  rounds on it, so once the result is known only a failing one is named.
- A filter for what it never made: a test created `list-a-${slug}` and `list-b-${slug}`, kept the titles starting
  `list-${slug}-` and expected two; the QA lead read it twice and called it sound.
- A fetch-style `body:` handed to Playwright's `request` fixture: the service received no body and answered 400 on
  two runs, and a product that passed every hidden test was stopped as failed.
- A sign-in as a user nothing in the suite creates: every product answered 401 on two runs of the held-out family.
- What the test process does not have: a restart test started a service on `process.env.DATA_DIR`, and AC-15 tests
  read `request.baseURL` (undefined) and `process.env.PORT`; the suite gives those only to the server it starts.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.acceptance import spec_dry_run, suite
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
NODE, PYTHON = "node-hono-native-api", "python-http-api"
PW = "import { test, expect } from '@playwright/test';\n"

KEPT_FILE_JS = PW + """import fs from 'node:fs/promises';
test('[AC-15] start.sh exists and contains expected commands', async () => {
  const content = await fs.readFile('./start.sh', 'utf8');
  expect(content).toContain('node src/main.ts');
  expect(content).toMatch(/DATA_DIR/);
});
test('[AC-1] creates', async ({ request }) => {
  expect((await request.post('/notes', { data: { title: 'a', body: 'b' } })).status()).toBe(201);
});
"""
KEPT_FILE_PY = '''import httpx
from pathlib import Path


def test_ac17_start_sh_exists_and_starts_service(base_url):
    start_sh = Path(__file__).resolve().parent.parent / "start.sh"
    content = start_sh.read_text(encoding="utf-8")
    assert "DATA_DIR" in content or "data" in content.lower()
    assert httpx.get(f"{base_url}/health").status_code == 200


def test_ac1_signup(base_url):
    assert httpx.post(f"{base_url}/signup", json={"username": "a", "password": "b"}).status_code == 201
'''
FILTERS_FOR_WHAT_IT_NEVER_MADE = PW + """test('[AC-2] lists', async ({ request }) => {
  const slug = Date.now();
  await request.post('/notes', { data: { title: `list-a-${slug}`, body: `body-a` } });
  await request.post('/notes', { data: { title: `list-b-${slug}`, body: `body-b` } });
  const notes = await (await request.get('/notes')).json();
  const mine = notes.filter((n) => n.title.startsWith(`list-${slug}-`));
  expect(mine.length).toBe(2);
});
"""
FETCH_BODY = PW + """test('[AC-1] creates', async ({ request }) => {
  const res = await request.post('/notes', {
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: 'a', body: 'b' }),
  });
  expect(res.status()).toBe(201);
});
"""
FETCH_BODY_THROUGH_A_HELPER = PW + """const fetchJSON = async (request, url, init = {}) => request.fetch(url, init);
test('[AC-1] creates', async ({ request }) => {
  const r = await fetchJSON(request, '/notes', { method: 'POST', body: JSON.stringify({ title: 'a' }) });
  expect(r.status()).toBe(201);
});
"""
JSON_OPTION = PW + """test('[AC-1] creates', async ({ request }) => {
  const res = await request.post('/notes', { json: { title: 'a', body: 'b' } });
  expect(res.status()).toBe(201);
  const created = await res.json();
  const upd = await request.put(`/notes/${created.id}`, {
    json: { title: 'n' },
  });
});
test('[AC-2] a route answers', async ({ page, request }) => {
  await page.route('**/x', (route) => route.fulfill({ json: { ok: true } }));
  const note = { json: 'a field called json' };
  await request.post('/notes', { data: note });
});
"""
SIGN_IN_HELPERS = '''import httpx


def _signup(base_url, username, password):
    return httpx.post(f"{base_url}/signup", json={"username": username, "password": password})


def _signin(base_url, username, password):
    return httpx.post(f"{base_url}/signin", json={"username": username, "password": password})

'''
SIGNS_IN_AS_NOBODY = SIGN_IN_HELPERS + '''
def test_ac3_creates(base_url):
    token = _signin(base_url, "ana", "secret").json()["token"]
    assert token
'''
SIGNS_IN_AS_NOBODY_JS = PW + """async function signIn(request, username, password) {
  return request.post('/signin', { data: { username, password } });
}
test('[AC-3] lists', async ({ request }) => {
  const res = await signIn(request, 'ana', 'secret');
  expect(res.status()).toBe(200);
});
"""
READS_THE_DATA_DIRECTORY = PW + """import { startService } from './service.cjs';
test('[AC-6] notes survive a restart', async ({ request }) => {
  await request.post('/notes', { data: { title: 'a', body: 'b' } });
  const second = await startService({ dataDir: process.env.DATA_DIR });
  const res = await request.get(second.baseURL + '/notes');
  expect((await res.json()).length).toBe(1);
  await second.stop();
});
"""
READS_BASEURL_AND_PORT = PW + """test('[AC-15] uses PORT', async ({ request }) => {
  const baseURL = request.baseURL;
  const portEnv = process.env.PORT ?? '3000';
  expect(baseURL).toContain(`:${portEnv}`);
});
"""


def _suite(tmp_path, files: dict[str, str], pack: str = NODE):
    contract.write(tmp_path, pack_named(pack), "notes", "Notes")
    folder = tmp_path / "notes" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text)
    return tmp_path


#: (check, pack, files, what each finding names, in order)
NAMED = {
    "kept-file-js": (suite.tests_that_assert_a_kept_file_s_text, NODE, {"a.spec.js": KEPT_FILE_JS},
                     [["line 3", "`start.sh`", "cannot pass on any product"]]),
    "kept-file-py": (suite.tests_that_assert_a_kept_file_s_text, PYTHON, {"test_api.py": KEPT_FILE_PY},
                     [["line 5", "`start.sh`", "cannot pass on any product"]]),
    "filters-for-what-it-never-made": (suite.tests_that_filter_for_what_they_never_made, NODE,
                                       {"api.spec.js": FILTERS_FOR_WHAT_IT_NEVER_MADE},
                                       [["line 7", "`list-${slug}-`", "`list-a-${slug}`"]]),
    "fetch-body": (suite.requests_with_a_fetch_body, NODE, {"notes.spec.js": FETCH_BODY},
                   [["line(s) 5", "data: { ... }"]]),
    "fetch-body-through-a-helper": (suite.requests_with_a_fetch_body, NODE,
                                    {"notes.spec.js": FETCH_BODY_THROUGH_A_HELPER}, [["a request body is passed"]]),
    "json-option-but-not-fulfill": (suite.requests_with_a_fetch_body, NODE, {"notes.spec.js": JSON_OPTION},
                                    [["line(s) 3, 7: a request body is passed as `json:`,"]]),
    "signs-in-as-nobody": (suite.tests_that_sign_in_as_nobody, PYTHON, {"test_api.py": SIGNS_IN_AS_NOBODY},
                           [["signs in as `ana`", "line 13", "nothing in the suite creates"]]),
    "signs-in-as-nobody-js": (suite.tests_that_sign_in_as_nobody, NODE, {"api.spec.js": SIGNS_IN_AS_NOBODY_JS},
                              [["signs in as `ana`"]]),
    "reads-the-data-directory": (suite.reads_of_what_the_test_does_not_have, NODE,
                                 {"crud.spec.js": READS_THE_DATA_DIRECTORY},
                                 [["line(s) 5", "process.env.DATA_DIR", "first.dataDir"]]),
    "reads-baseurl-and-port": (suite.reads_of_what_the_test_does_not_have, NODE,
                               {"start.spec.js": READS_BASEURL_AND_PORT},
                               [["line(s) 3", "`baseURL`"], ["line(s) 4", "PORT"]]),
}


@pytest.mark.parametrize("check, pack, files, expected", NAMED.values(), ids=NAMED.keys())
def test_a_test_no_product_can_pass_is_named_with_its_line(tmp_path, check, pack, files, expected):
    found = check(_suite(tmp_path, files, pack))

    assert len(found) == len(expected)
    for finding, fragments in zip(found, expected):
        assert all(fragment in finding for fragment in fragments), finding
        assert not BANNED.search(finding)


@pytest.mark.parametrize("check, pack, files, expected", NAMED.values(), ids=NAMED.keys())
def test_it_is_among_the_tests_that_cannot_pass(tmp_path, monkeypatch, check, pack, files, expected):
    monkeypatch.setattr(spec_dry_run, "findings", lambda root: [])  # it runs the suite's own runner

    cannot = suite.tests_that_cannot_pass(_suite(tmp_path, files, pack), suite.AcceptanceResult(ran=False))

    for fragments in expected:
        assert any(all(fragment in item for fragment in fragments) for item in cannot), fragments


LEFT_ALONE = {
    "a-product-file-read": (suite.tests_that_assert_a_kept_file_s_text, NODE, {"a.spec.js": PW + """import fs from 'node:fs/promises';
test('[AC-6] data is written under DATA_DIR', async ({ request }) => {
  await request.post('/notes', { data: { title: 'a', body: 'b' } });
  const kept = await fs.readFile(process.env.DATA_DIR + '/notes.json', 'utf8');
  expect(kept).toContain('"a"');
});
"""}),
    "a-python-test-that-only-uses-the-service": (suite.tests_that_assert_a_kept_file_s_text, PYTHON, {"test_api.py": '''import httpx


def test_ac6_data_survives_a_restart(base_url, service):
    httpx.post(f"{base_url}/signup", json={"username": "a", "password": "b"})
    service.restart()
    assert httpx.post(f"{base_url}/signup", json={"username": "a", "password": "b"}).status_code == 409
'''}),
    "matching-filters-and-free-expressions": (suite.tests_that_filter_for_what_they_never_made, NODE, {"api.spec.js": PW + """test('[AC-2] lists', async ({ request }) => {
  const slug = Date.now();
  await request.post('/notes', { data: { title: `list-${slug}-a`, body: 'x' } });
  await request.post('/notes', { data: { title: `list-${slug}-b`, body: 'y' } });
  const notes = await (await request.get('/notes')).json();
  expect(notes.filter((n) => n.title.startsWith(`list-${slug}-`)).length).toBe(2);
  expect(notes.filter((n) => n.title.includes(`${other}`)).length).toBe(0);
  expect(notes.find((n) => n.body === 'y')).toBeTruthy();
});
"""}),
    # Measured: `createNote(request, 'QA-crud-title', ...)` then `n.title === 'QA-crud-title'` was flagged.
    "a-value-sent-through-a-helper-given-the-fixture": (suite.tests_that_filter_for_what_they_never_made, NODE, {"api.spec.js": PW + """async function createNote(request, title, body) {
  const res = await request.post('/notes', { data: { title, body } });
  return { status: res.status(), body: await res.json() };
}
test('[AC-16] full CRUD cycle works end-to-end', async ({ request }) => {
  const createRes = await createNote(request, 'QA-crud-title', 'QA-crud-body');
  const notes = await (await request.get('/notes')).json();
  expect(notes.some((n) => n.id === createRes.body.id && n.title === 'QA-crud-title')).toBeTruthy();
  const res = await request.put('/notes/' + createRes.body.id, { data: { title: 'QA-crud-updated', body: 'b' } });
  expect((await res.json()).title).toBe('QA-crud-updated');
});
"""}),
    # Measured: `typeof n.title === 'string'` was read as keeping titles equal to "string".
    "a-type-test": (suite.tests_that_filter_for_what_they_never_made, NODE, {"api.spec.js": PW + """test('[AC-7] shape', async ({ request }) => {
  const prefix = `shape-${Date.now()}`;
  await request.post('/notes', { data: { title: `${prefix}-note`, body: 'b' } });
  const notes = await (await request.get('/notes')).json();
  const found = notes.filter(n => typeof n.title === 'string' && n.title.startsWith(prefix));
  expect(found.length).toBeGreaterThan(0);
});
"""}),
    "a-note-whose-field-is-called-body": (suite.requests_with_a_fetch_body, NODE, {"notes.spec.js": PW + """test('[AC-1] creates', async ({ request }) => {
  const res = await request.post('/notes', { data: { title: 'a', body: 'b' } });
  expect(res.status()).toBe(201);
  const note = { title: 'x', body: 'y' };
  expect((await request.put('/notes/1', { data: note })).status()).toBe(200);
});
"""}),
    "a-test-that-signs-the-user-up-first": (suite.tests_that_sign_in_as_nobody, PYTHON, {"test_api.py": SIGN_IN_HELPERS + '''
def test_ac3_creates(base_url):
    _signup(base_url, "ana", "secret")
    token = _signin(base_url, "ana", "secret").json()["token"]
    assert token
'''}),
    "a-test-that-expects-the-refusal": (suite.tests_that_sign_in_as_nobody, PYTHON, {"test_api.py": SIGN_IN_HELPERS + '''
def test_ac10_unknown_user(base_url):
    assert _signin(base_url, "nobody", "secret").status_code == 401
'''}),
    "a-user-a-fixture-creates": (suite.tests_that_sign_in_as_nobody, PYTHON, {"test_api.py": SIGN_IN_HELPERS + '''
def test_ac3_creates(base_url):
    token = _signin(base_url, "seeded", "secret").json()["token"]
    assert token
''', "conftest.py": '''import pytest


@pytest.fixture(scope="session", autouse=True)
def seeded_user(base_url):
    import httpx
    httpx.post(f"{base_url}/users", json={"username": "seeded", "password": "secret"})
'''}),
    "a-pack-without-a-data-directory-variable": (suite.reads_of_what_the_test_does_not_have, "browser-javascript",
                                                 {"crud.spec.js": READS_THE_DATA_DIRECTORY}),
    # Measured on a held-out run: QA replaced a flagged probe with a test whose comment explained why the probe was
    # wrong, and the check read the comment as code.
    "a-comment-that-names-the-variable": (suite.reads_of_what_the_test_does_not_have, NODE, {"crud.spec.js": PW + """// This file replaces the runner probe that read `process.env.DATA_DIR` and `process.env.PORT`, which no test
// can have: the suite gives them only to the server it starts. A test reaches the product through `request`,
// and `request.baseURL` is undefined, so none of them is read here.
/* A block comment may name `process.env.DATA_DIR` too. */
test('[AC-1] lists', async ({ request }) => {
  expect((await request.get('/notes')).status()).toBe(200);
});
"""}),
    "the-baseurl-argument": (suite.reads_of_what_the_test_does_not_have, NODE, {"start.spec.js": PW + """test('[AC-15] listens on 127.0.0.1', async ({ request, baseURL }) => {
  expect(baseURL.startsWith('http://127.0.0.1:')).toBeTruthy();
  expect((await request.get('/health')).status()).toBe(200);
});
"""}),
}


@pytest.mark.parametrize("check, pack, files", LEFT_ALONE.values(), ids=LEFT_ALONE.keys())
def test_a_test_that_can_pass_is_left_alone(tmp_path, check, pack, files):
    assert check(_suite(tmp_path, files, pack)) == []


@pytest.mark.parametrize("pack, files, name", [
    (NODE, {"a.spec.js": KEPT_FILE_JS}, "[AC-15] start.sh exists and contains expected commands"),
    (PYTHON, {"test_api.py": KEPT_FILE_PY}, "test_ac17_start_sh_exists_and_starts_service"),
], ids=["js", "py"])
def test_once_the_result_is_known_only_a_failing_read_of_the_kept_file_is_named(tmp_path, pack, files, name):
    root = _suite(tmp_path, files, pack)

    def ran(outcome):
        return SimpleNamespace(ran=True, report=SimpleNamespace(tests=[SimpleNamespace(name=name, outcome=outcome)]))

    assert suite.tests_that_assert_a_kept_file_s_text(root, ran("passed")) == []
    assert len(suite.tests_that_assert_a_kept_file_s_text(root, ran("failed"))) == 1


def test_the_restart_guide_keeps_the_helper_to_the_restart_criterion():
    """The restart helper's guide had told QA to "write with fetch", which invited the fetch-style body."""
    guide = pack_named(NODE).acceptance_guide
    assert "only that criterion uses the" in guide and "data: { ... }" in guide
    assert "with fetch" not in guide
    assert not BANNED.search(guide.split("A criterion about the data")[-1])
