"""A test that reads the `request` fixture's `status` or `body` without calling it cannot pass on any product, and the
review says so with the correction.

Measured on two runs: `expect(response.status).toBe(201)` compared a function with 201 on every product; and
`created.body.id` was `undefined`, the next request went to `/notes/undefined`, and two sprint attempts of fixes went
on a test no product passes.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

STATUS_AS_A_PROPERTY = """import { test, expect } from '@playwright/test';
test('[AC-1] creates', async ({ request }) => {
  const response = await request.post('/notes', { data: { title: 'a', body: 'b' } });
  expect(response.status).toBe(201);
  expect(response.ok).toBeTruthy();
});
"""
BODY_AS_A_PROPERTY = """import { test, expect } from '@playwright/test';
test('[AC-16] contract', async ({ request }) => {
  const created = await request.post('/notes', { data: { title: 'Valid', body: 'body' } });
  expect(created.status()).toBe(201);
  const verify = await request.get(`/notes/${created.body.id}`);
  expect(verify.status()).toBe(200);
});
"""
CALLED = """import { test, expect } from '@playwright/test';
test('[AC-1] creates', async ({ request }) => {
  const res = await request.post('/notes', { data: { title: 'a', body: 'b' } });
  expect(res.status()).toBe(201);
  expect(res.ok()).toBeTruthy();
  expect(res.headers()['content-type']).toContain('json');
  const id = (await res.json()).id;
  const raw = await res.body();
  expect(raw.length).toBeGreaterThan(0);
  const plain = await fetch('http://127.0.0.1:1/notes');
  expect(plain.status).toBe(200);
});
"""


def _suite(tmp_path, text):
    contract.write(tmp_path, pack_named("node-hono-native-api"), "notes", "Notes")
    folder = tmp_path / "notes" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "notes.spec.js").write_text(text)
    return tmp_path


@pytest.mark.parametrize("text, facts", [
    (STATUS_AS_A_PROPERTY, ["line(s) 4, 5", "res.status()"]),
    (BODY_AS_A_PROPERTY, ["line(s) 5", "`.body.<field>`", "(await created.json()).id"]),
], ids=["status", "body"])
def test_a_property_read_is_found_with_its_lines_and_correction(tmp_path, text, facts):
    [found] = suite.responses_read_without_the_call(_suite(tmp_path, text))

    assert all(fact in found for fact in facts), found
    assert not BANNED.search(found)


def test_called_methods_and_a_plain_fetch_response_are_left_alone(tmp_path):
    assert suite.responses_read_without_the_call(_suite(tmp_path, CALLED)) == []


def test_it_is_one_of_the_checks_that_reopen_a_locked_suite(tmp_path):
    found = suite.tests_that_cannot_pass(_suite(tmp_path, STATUS_AS_A_PROPERTY),
                                         SimpleNamespace(ran=True, report=SimpleNamespace(tests=[])))

    assert any("line(s) 4, 5" in item and "res.status()" in item for item in found)
