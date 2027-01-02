"""A locked test that wants the sign-up route refused without a token is at fault, not the product that lets a caller sign
up (M2.8): "every other request" was read apart from the lines it refers back to."""
from __future__ import annotations

import re

import pytest

from app.acceptance import junit, suite
from app.acceptance.criteria import number

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BRIEF = ("# Brief\n## Interface\n"
         "- `POST /auth/register` with a name and a password answers 201, or 409 when the name is taken\n"
         "- `POST /auth/login` answers 200 with a token, or 401 when they match no account\n"
         "- `POST /prices` answers 201 with the price\n"
         "- Every other request sends a token; without a valid one it answers 401\n")
TEST = "[AC-4] every route needs a token"


def _found(root, message: str) -> list[str]:
    (root / ".project-directory").write_text("prices\n")
    suite.save_criteria(root, number(BRIEF))
    result = suite.AcceptanceResult(ran=True, report=junit.Report(found=True, tests=[
        junit.TestResult(name=TEST, outcome="failed", message=message)]))
    return [item for item in suite.tests_that_cannot_pass(root, result) if "before holding any token" in item]


@pytest.mark.parametrize("message", [
    "Error: POST /auth/register without a valid token answers 401\n\nexpect(received).toBe(expected)\n\n"
    "Expected: 401\nReceived: 201",
    "AssertionError: POST /auth/register without a token\nassert 201 == 401",
])
def test_it_is_named_with_the_brief_s_line(tmp_path, message):
    (finding,) = _found(tmp_path, message)

    assert TEST in finding and "or 409 when the name is taken" in finding
    assert not BANNED.search(finding)


@pytest.mark.parametrize("message", [
    "POST /prices without a token answers 401\nExpected: 401\nReceived: 201",
    "POST /auth/login with a wrong password answers 401\nExpected: 401\nReceived: 200",
    "POST /auth/register answers 201\nExpected: 201\nReceived: 401",
], ids=["a route that needs one", "a sign-in the brief refuses", "a product that refuses sign-up"])
def test_a_right_test_is_not(tmp_path, message):
    assert _found(tmp_path, message) == []
