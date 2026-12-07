"""A locked test whose failure shows it broke by its own code is the test's bug, not the product's.

- An address the suite never serves: an acceptance helper built `new URL('/api/tasks', 'http://localhost')` instead of
  using `baseURL`, and every test that listed items failed on `connect ECONNREFUSED ::1:80` - charged to the product,
  while a fixer looked for a server never meant to answer there.
- A set holding a dict: QA wrote `json={{"title": ""}}` (double braces from a template); the line raised `TypeError:
  unhashable type` before any request, five criteria could not pass, and the sprint spent two hours on them while the
  hidden tests passed 10 of 10.
- Playwright refusing the spec's shape: a test left unclosed had the next two written inside its body, and the outer
  one failed with "did not expect test() to be called here"; round after round it went to the product's fixers.
"""
from __future__ import annotations

import re

import pytest

from app.stacks.packs import ALL_PACKS, _javascript, _python


def _broke_itself(patterns, message):
    return any(re.search(pattern, message, re.I | re.M) for pattern in patterns)


@pytest.mark.parametrize("patterns, message", [
    (_javascript.TEST_BUGS,
     "Error: apiRequestContext.get: connect ECONNREFUSED ::1:80\nCall log:\n  - → GET http://localhost/api/tasks"),
    (_javascript.TEST_BUGS, "Error: apiRequestContext.post: connect ECONNREFUSED 127.0.0.1:80"),
    (_python.TEST_BUGS, "requests.exceptions.ConnectionError: HTTPConnectionPool(host='localhost', port=80): Max retries "
                        "exceeded with url: /api/tasks (Caused by NewConnectionError: [Errno 111] Connection refused)"),
    (_python.TEST_BUGS, "TypeError: unhashable type: 'dict'\nbase_url = 'http://127.0.0.1:59249'"),
    (_python.TEST_BUGS, "acceptance/test_ac20.py:14: TypeError: unhashable type: 'list'"),
    (_python.TEST_BUGS, "TypeError: unhashable type: 'set'"),
    (_javascript.TEST_BUGS, "Error: Playwright Test did not expect test() to be called here."),
    (_javascript.TEST_BUGS, "Error: First argument must use the object destructuring pattern: page"),
], ids=["node-port-80-v6", "node-port-80-v4", "python-port-80", "unhashable-dict", "unhashable-list", "unhashable-set",
        "test-inside-a-test", "fixture-not-destructured"])
def test_a_failure_in_the_test_s_own_code_is_the_test_s_bug(patterns, message):
    assert _broke_itself(patterns, message)


@pytest.mark.parametrize("patterns, message", [
    # The product not listening on the suite's port is the product's to fix.
    (_javascript.TEST_BUGS, "Error: apiRequestContext.get: connect ECONNREFUSED 127.0.0.1:39811"),
    (_python.TEST_BUGS, "HTTPConnectionPool(host='127.0.0.1', port=39811): Max retries exceeded"),
    (_python.TEST_BUGS, "assert 409 == 201\n + where 409 = <Response [409 Conflict]>.status_code"),
    (_python.TEST_BUGS, "KeyError: 'token'"),
    (_python.TEST_BUGS, "TypeError: 'NoneType' object is not subscriptable"),
    (_python.TEST_BUGS, "ImportError: cannot import name 'app' from 'tasks_api'"),
], ids=["node-suite-port", "python-suite-port", "conflict", "missing-key", "none-subscripted", "import-error"])
def test_the_product_s_answers_stay_the_product_s(patterns, message):
    assert not _broke_itself(patterns, message)


def test_every_python_service_pack_carries_the_unhashable_pattern():
    packs = [pack for pack in ALL_PACKS if pack.language == "python" and pack.kind == "http_api"]

    assert packs
    assert all(any("unhashable" in pattern for pattern in pack.test_bugs) for pack in packs)
