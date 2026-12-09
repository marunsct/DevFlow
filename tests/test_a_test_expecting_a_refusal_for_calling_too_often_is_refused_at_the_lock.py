"""A test that expects a refusal for calling too often, under no identity of its own, is refused at the lock (LF.2130).

Measured on a medium run: a gate finding asked for a test of a sign-in limit the brief never named; the test signed in
21 times and expected 429, and was locked. The suite runs every file against one service from one address, and the
acceptance start gives the product `CLIENT_RATE_LIMIT` at 1000 or more (the test server's contract, LF.2109): a product
that keeps the contract never refuses such a test, and one that refuses it refuses the rest of the suite. The suite
could not be green as a whole for the rest of the run. The lock now sends such a test back to its writers, naming it
and the contract; a test calling under a caller header or key of its own is left alone.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.acceptance import client_limits
from tests.the_acceptance_review import a_service_suite, measured, recorded_checks, reviewed

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The measured shape: sign in again and again, then expect the last answer to be a refusal.
SIGNS_IN_TILL_REFUSED = """import { test, expect } from '@playwright/test';
test('[AC-1] signs in', async ({ request }) => {
  const res = await request.post('/api/auth/login', { data: { email: 'a@x.io', password: 'pw123456' } });
  expect(res.status()).toBe(200);
});
test('[AC-2] refuses a client that signs in too often', async ({ request }) => {
  let res;
  for (let i = 0; i < 21; i++) {
    res = await request.post('/api/auth/login', { data: { email: 'a@x.io', password: 'wrong' } });
  }
  expect(res.status()).toBe(429);
});
"""
BOTH_PASS = measured(("api.spec.js › [AC-1] signs in", "passed"),
                     ("api.spec.js › [AC-2] refuses a client that signs in too often", "passed"))


def _a_suite(root: Path, text: str, name: str = "api.spec.js") -> Path:
    return a_service_suite(root, text, name=name, criteria=("AC-1", "AC-2"))


def test_the_lock_sends_the_test_back_to_its_writers_naming_it_and_the_contract(tmp_path):
    _a_suite(tmp_path, SIGNS_IN_TILL_REFUSED)

    update, _ = reviewed(tmp_path, BOTH_PASS, rounds=1)

    assert update["stage"] == "acceptance_author"
    found = [item for item in update["acceptance_feedback"] if "for calling too often" in str(item)]
    assert len(found) == 1
    assert "`[AC-2] refuses a client that signs in too often`" in found[0]
    assert "`CLIENT_RATE_LIMIT`" in found[0] and "under a client identity of its own" in found[0]
    assert "[AC-1] signs in`" not in found[0]
    assert not BANNED.search(found[0])
    assert "tests_expecting_a_refusal_for_calling_too_often" in recorded_checks(tmp_path)


def test_at_the_review_s_limit_it_goes_back_once_as_a_test_no_product_can_pass(tmp_path):
    _a_suite(tmp_path, SIGNS_IN_TILL_REFUSED)

    update, _ = reviewed(tmp_path, BOTH_PASS, rounds=3)

    assert update["stage"] == "acceptance_author"
    assert any("for calling too often" in str(item) for item in update["acceptance_feedback"])


def test_a_test_calling_under_a_caller_header_of_its_own_is_locked(tmp_path):
    _a_suite(tmp_path, SIGNS_IN_TILL_REFUSED.replace(
        "{ data: { email: 'a@x.io', password: 'wrong' } }",
        "{ data: { email: 'a@x.io', password: 'wrong' }, headers: { 'X-Forwarded-For': '10.9.9.9' } }"))

    update, _ = reviewed(tmp_path, BOTH_PASS, rounds=1)

    assert update.get("stage") != "acceptance_author"


A_PYTHON_SUITE = '''
def test_ac2_refuses_after_too_many_calls(client):
    for _ in range(30):
        response = client.post("/api/auth/login", json={"email": "a@x.io", "password": "wrong"})
    assert response.status_code == 429
'''


def test_a_python_test_is_read_the_same_way(tmp_path):
    _a_suite(tmp_path, A_PYTHON_SUITE, name="test_api.py")

    found = client_limits.tests_expecting_a_refusal_for_calling_too_often(tmp_path)

    assert len(found) == 1 and "`test_ac2_refuses_after_too_many_calls`" in found[0]


@pytest.mark.parametrize("change", [
    pytest.param(("expect(res.status()).toBe(429);", "expect(res.status()).not.toBe(429);"), id="asserts no refusal"),
    pytest.param(("expect(res.status()).toBe(429);", "expect([200, 401, 429]).toContain(res.status());"),
                 id="allows any of several answers"),
    pytest.param(("for (let i = 0; i < 21; i++) {", "{"), id="calls once"),
    pytest.param(("{ data: { email: 'a@x.io', password: 'wrong' } }",
                  "{ data: { email: 'a@x.io', password: 'wrong' }, headers: { 'x-api-key': key } }"),
                 id="calls under a key of its own"),
    pytest.param(("let res;", "const email = `u${Date.now()}@x.io`;\n  await request.post('/api/auth/register', "
                  "{ data: { email, password: 'pw123456' } });\n  let res;"), id="makes an account of its own"),
])
def test_what_is_not_the_clear_pattern_is_left_alone(tmp_path, change):
    _a_suite(tmp_path, SIGNS_IN_TILL_REFUSED.replace(*change))

    assert client_limits.tests_expecting_a_refusal_for_calling_too_often(tmp_path) == []


def test_the_refusal_said_in_words_is_read_too(tmp_path):
    _a_suite(tmp_path, SIGNS_IN_TILL_REFUSED.replace(
        "expect(res.status()).toBe(429);", "expect(await res.text()).toMatch(/too many requests/i);"))

    assert len(client_limits.tests_expecting_a_refusal_for_calling_too_often(tmp_path)) == 1
