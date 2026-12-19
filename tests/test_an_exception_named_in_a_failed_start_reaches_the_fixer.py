"""The line naming the exception that stopped a product reaches the fixer, whatever the exception is called.

Measured on one run: every request to a service raised a `RuntimeError` at start. The excerpt keeps the lines that
state a cause, and its pattern asked for the word "error" on its own, so `RuntimeError: ...` was dropped with the
frames around it. Two fixes were made from the hint under it, and the sprint was planned again.
"""
from __future__ import annotations

import pytest

from app.acceptance import suite

_AFTER = "\n".join(
    ["E", "E                   This typically means a request was needed.", "E                   See the documentation.",
     "E                   [12] [INFO] Handling signal: term", "E                   [12] [INFO] Worker exiting",
     "E                   [12] [INFO] Shutting down: Master", "acceptance/conftest.py:64: Failed",
     "acceptance/conftest.py:64: Failed", "1 failed in 3.00s"])


def _a_failed_start(*traceback_lines: str) -> str:
    head = ["failed on setup with \"Failed: The service did not start:", "  Traceback (most recent call last):",
            "  File \"/venv/site-packages/server/sync.py\", line 141, in handle"]
    frames = [f"  File \"/venv/site-packages/server/part{n}.py\", line {n}, in run" for n in range(6)]
    return "\n".join([*head, *frames, *traceback_lines, _AFTER])


@pytest.mark.parametrize("named", [
    "E                   RuntimeError: Working outside of application context.",
    "E                   sqlite3.OperationalError: no such table: rooms",
    "KeyError: 'DATA_DIR'",
    "java.lang.IllegalStateException: Port already bound",
    "System.InvalidOperationException: Unable to resolve service",
])
def test_the_line_naming_the_exception_is_in_the_problem(named):
    problem = suite.the_product_did_not_start(_a_failed_start(named))

    assert named.strip() in problem


def test_the_last_cause_is_kept_when_many_lines_before_it_state_one():
    noise = [f"  [ERROR] attempt {n} could not be served" for n in range(12)]

    problem = suite.the_product_did_not_start(_a_failed_start(*noise, "ValueError: the port is not a number"))

    assert "ValueError: the port is not a number" in problem
    assert "attempt 0 could not be served" in problem
