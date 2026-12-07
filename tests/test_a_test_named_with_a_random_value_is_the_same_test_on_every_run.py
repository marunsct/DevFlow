"""A test whose name carries a per-run value is the same test on every run.

Measured on a small-model run: an acceptance test was parametrized on a random user name
(`test_ac1_signup[user_02dc5292-password123]`), so every measurement named it differently. Each fix "broke" the test that
passed before it, and seven fixes - one of which had made three tests pass - were reverted for it.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import ci


def _test(name, outcome="passed", file="acceptance/test_signup.py"):
    return SimpleNamespace(name=name, outcome=outcome, file=file, within="", suite="")


BEFORE = "test_ac1_signup[user_02dc5292-password123]"
AFTER = "test_ac1_signup[user_9f3a71b0-password123]"


@pytest.mark.parametrize("before, outcome, regressions", [
    (ci.outcomes_of([_test(BEFORE)]), "passed", []),
    (ci.outcomes_of([_test(BEFORE)]), "failed",
     ["acceptance: acceptance/test_signup.py › test_ac1_signup[user_~-password123]"]),
    # A snapshot kept before keys were stable still matches.
    ({f"acceptance/test_signup.py › {BEFORE}": "passed"}, "passed", []),
], ids=["the-random-part-makes-no-new-test", "really-stopped-passing", "a-snapshot-from-before-stable-keys"])
def test_a_test_is_matched_across_runs_whatever_random_value_its_name_carries(before, outcome, regressions):
    after = ci.outcomes_of([_test(AFTER, outcome=outcome)])

    assert ci.regressions(
        ci.Snapshot(label="b", acceptance=before, acceptance_ran=True),
        ci.Snapshot(label="a", acceptance=after, acceptance_ran=True),
    ) == regressions


def test_ordinary_names_are_left_alone():
    for name in ("test_ac1_signup", "test_list_notes[3-201]", "test_adds a note", "Notes › [AC-2] deletes a note"):
        assert ci.stable(name) == name
    assert ci.stable("a-1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e-z") == "a-~-z"
