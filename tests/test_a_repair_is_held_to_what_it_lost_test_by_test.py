"""Whether a repair left the suite worse is read test by test, not by how many ran (LF.2468).

Measured on a library run: every failing locked test was wrong, the right repairs ran or passed fewer tests - a wrong
row out of a table, a test the product had been bent to - and each was put back. What a repair may not do is the same:
lose a test it was not sent for, or a check of one it was.
"""
from __future__ import annotations

import pytest

from a_locked_suite import locked, ran, sent_for_repair

from app.acceptance import suite, suite_repair

SUITE = "".join(f"def test_ac1_{name}(case):\n    assert made(case) == '{name}'\n\n\n" for name in ("spaces", "signs", "sums"))
BEFORE = {"test_ac1_spaces[a]": "passed", "test_ac1_spaces[b]": "failed", "test_ac1_signs": "passed",
          "test_ac1_sums": "passed"}


def _under_repair(root, *names, on=suite_repair.ON_A_JUDGEMENT):
    locked(root, {"test_a.py": SUITE}, BEFORE)
    sent_for_repair(root, list(names), on=on)


def test_a_wrong_case_taken_out_of_the_test_sent_for_is_no_loss(tmp_path):
    _under_repair(tmp_path, "test_ac1_spaces[b]")

    assert suite.a_repair_that_made_it_worse(
        tmp_path, ran({"test_ac1_spaces[a]": "passed", "test_ac1_signs": "passed", "test_ac1_sums": "passed"})) == ""


def test_a_test_ruled_wrong_that_passed_may_fail_once_it_is_right(tmp_path):
    _under_repair(tmp_path, "test_ac1_signs")

    assert suite.a_repair_that_made_it_worse(tmp_path, ran({**BEFORE, "test_ac1_signs": "failed"})) == ""


@pytest.mark.parametrize("sent, after", [
    ("test_ac1_spaces[b]", {k: v for k, v in BEFORE.items() if k != "test_ac1_sums"}),
    ("test_ac1_spaces[b]", {**BEFORE, "test_ac1_sums": "failed"}),
    ("test_ac1_spaces[b]", {k: v for k, v in BEFORE.items() if "spaces" not in k}),
    ("test_ac1_spaces[b]", {**BEFORE, "test_ac1_spaces[a]": "failed"}),
    ("test_ac1_signs", {k: v for k, v in BEFORE.items() if k != "test_ac1_signs"}),
], ids=["another test dropped", "another test now fails", "the test itself dropped", "a right case of it now fails",
        "the test ruled wrong dropped"])
def test_what_a_repair_may_not_lose_is_still_a_loss(tmp_path, sent, after):
    _under_repair(tmp_path, sent)

    assert suite.a_repair_that_made_it_worse(tmp_path, ran(after))


def test_a_passing_test_sent_on_the_checks_alone_may_not_fail_after(tmp_path):
    _under_repair(tmp_path, "test_ac1_signs", on=suite_repair.ON_THE_CHECKS)

    assert suite.a_repair_that_made_it_worse(tmp_path, ran({**BEFORE, "test_ac1_signs": "failed"}))
