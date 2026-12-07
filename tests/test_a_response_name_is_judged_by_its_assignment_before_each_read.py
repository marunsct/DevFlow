"""A response name is judged by the assignment before each read, not by one kind for the whole file.

Measured on one run: a spec held `const getResp = await request.get(...)` in one test and
`const getResp = await fetch(...)` in the restart test. The checks bound each name to one kind for the whole file, so
the restart test's correct `getResp.status` was called wrong for the fixture, and its correct `fetch(..., { body })` was
called a fetch-style body handed to the fixture. QA was sent to "repair" right lines, and the suite went round its
review again and again without locking.

Measured on another: a helper held `const res = await request.post(...)` and returned `{ status, body: await
res.json() }`. A test's own `const res = await createNote(...)` kept the kind of the helper's `res`, so the right
`res.body.title` was called a fixture response read as `.body.<field>`, with a correction that would have called
`.json()` on a plain object.
"""
from __future__ import annotations

from app.acceptance import suite
from app.stacks import contract, pack_named

SPEC = """import { test, expect } from '@playwright/test';
test('[AC-5] deletes', async ({ request }) => {
  const getResp = await request.get(`/notes/${id}`);
  expect(getResp.status).toBe(404);
});
test('[AC-6] survives a restart', async () => {
  const createResp = await fetch(`${first.baseURL}/notes`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: 'Persist', body: 'Data' })
  });
  expect(createResp.status).toBe(201);
  const getResp = await fetch(`${second.baseURL}/notes/${id}`);
  expect(getResp.status).toBe(200);
});
"""

HELPER = """import { test, expect } from '@playwright/test';
async function createNote(request, title) {
  const res = await request.post('/notes', { data: { title } });
  return { status: res.status(), body: await res.json() };
}
"""


def _suite(tmp_path, text=SPEC):
    contract.write(tmp_path, pack_named("node-hono-native-api"), "notes", "Notes")
    folder = tmp_path / "notes" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "notes.spec.js").write_text(text)
    return tmp_path


def test_only_the_fixture_s_uncalled_status_is_named(tmp_path):
    found = suite.responses_read_without_the_call(_suite(tmp_path))
    assert len(found) == 1 and "line(s) 4:" in found[0]


def test_a_body_in_a_plain_fetch_call_is_not_called_the_fixture_s(tmp_path):
    assert suite.requests_with_a_fetch_body(_suite(tmp_path)) == []


def test_nothing_is_named_wrong_for_fetch_either(tmp_path):
    assert suite.fetch_calls_written_like_the_fixture(_suite(tmp_path)) == []


def test_a_helper_s_answer_read_as_its_own_fields_is_no_finding(tmp_path):
    body = """test('[AC-1] creates', async ({ request }) => {
  const res = await createNote(request, 'a');
  expect(res.status).toBe(201);
  expect(res.body.title).toBe('a');
});
"""
    assert suite.responses_read_without_the_call(_suite(tmp_path, HELPER + body)) == []


def test_the_fixture_s_own_response_read_so_after_a_helper_is_still_found(tmp_path):
    body = """test('[AC-1] creates', async ({ request }) => {
  const res = await createNote(request, 'a');
  expect(res.body.title).toBe('a');
});
test('[AC-2] reads', async ({ request }) => {
  const res = await request.get('/notes/1');
  expect(res.body.title).toBe('a');
});
"""
    found = suite.responses_read_without_the_call(_suite(tmp_path, HELPER + body))
    assert len(found) == 1
    assert "line(s) 12:" in found[0]
