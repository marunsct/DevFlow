"""A suite run's summary names a bounded number of failed tests per criterion, then says how many more failed.

Measured on a library run whose acceptance suite was parametrized over every value of its input range: 8,077 tests
failed, the summary listed each one with its message, and the QA lead's review request came to 303,776 tokens against
a model context of 170,000. The model server refused it, every retry the same, and the run failed. A criterion with a
handful of failures is listed whole, as before.
"""

from __future__ import annotations

import re

from app.acceptance.suite import AcceptanceResult, CriterionResult

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _result(failures: int) -> AcceptanceResult:
    tests = [
        {"name": f"test_round_trip[{n}]", "outcome": "failed",
         "message": f"AssertionError: assert 'MMMCMXCIX' == 'MMMCMXCVIII' for n={n}"}
        for n in range(1, failures + 1)
    ]
    criteria = {
        "AC-1": CriterionResult("AC-1", "every number from 1 to 3999 converts and converts back", "failed", tests),
        "AC-2": CriterionResult("AC-2", "a number outside the range is refused", "failed", [
            {"name": "test_zero_is_refused", "outcome": "failed", "message": "AssertionError: no error raised"},
            {"name": "test_4000_is_refused", "outcome": "failed", "message": "AssertionError: no error raised"},
        ]),
    }
    return AcceptanceResult(ran=True, exit_code=1, command="pytest acceptance", criteria=criteria)


def test_thousands_of_failures_of_one_criterion_keep_the_summary_small_and_say_how_many_more():
    shown = _result(8077).summary()

    assert len(shown) < 20_000
    assert "test_round_trip[1]" in shown
    assert "test_round_trip[8077]" not in shown
    assert re.search(r"\b80\d\d more\b", shown)


def test_a_few_failures_are_all_listed():
    shown = _result(3).summary()

    for name in ("test_round_trip[1]", "test_round_trip[2]", "test_round_trip[3]",
                 "test_zero_is_refused", "test_4000_is_refused"):
        assert name in shown
    assert "more" not in shown


def test_the_note_on_the_failures_not_listed_avoids_the_banned_words():
    shown = _result(500).summary()
    note = [line for line in shown.splitlines() if "more" in line]

    assert note
    assert not BANNED.search("\n".join(note))
