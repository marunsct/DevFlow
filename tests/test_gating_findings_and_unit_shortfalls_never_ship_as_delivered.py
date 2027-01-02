"""A gating review finding still open, or unit tests short of a full run, never ship as plain "delivered".

Measured on the releases of one frozen version: a full-stack run whose milestone review raised twice, as major, that the
page's unit tests never ran (filtered to minor, still open) read "delivered"; so did a service run whose failing unit
test was marked skipped at release, and one with four unit tests set aside.
"""
from __future__ import annotations

import pytest

from app.completion_verdict import is_blocking, verdict

_FILTERED = ("A review finding filtered below its severity is still open at release (milestone review, [major], "
             "recorded minor): The Vitest page unit suite never runs: bookmarks/tests/test_page.test.js has not been "
             "moved to bookmarks/tests/client/.")
_ACCEPTED_PAST = ("A review finding of a gating severity is still open at release (milestone review, [major]): the "
                  "405 JSON error handler is not implemented.")
_MARKED_SKIPPED = ("1 unit test(s) were set aside, not raised as defects: the project's own unit tests failed when the "
                   "CI file's unit test step ran at release while the locked acceptance suite passed in full; each was "
                   "marked skipped in its own file, whose other tests pass, so the CI file runs the rest: pytest "
                   "tests/test_timing.py::test_tokens_expire.")
_SET_ASIDE = ("4 unit test(s) were set aside, not raised as defects: it failed in 2 measurements of the product while "
              "the locked acceptance suite passed in full: tests/app.test.js > returns 400 when request body is a number.")
_SHIPPED_FAILING = ("2 of the project's own unit tests still fail and ship failing (the locked acceptance suite passes; "
                    "the fixes did not close them): test_a; test_b.")
_NONE_COLLECTED = "The product ships no unit tests: its unit test command ran none and exited as a pass."
_ASSUMED = "Assumed at intake where the brief does not say: Which of 400 and 422 is returned? -> as the brief states it."


@pytest.mark.parametrize("gap", [_FILTERED, _ACCEPTED_PAST], ids=["filtered below its severity", "accepted past"])
def test_a_gating_review_finding_still_open_is_a_known_defect(gap):
    assert verdict([_ASSUMED, gap]) == "delivered_with_known_defects"
    assert not is_blocking(gap)


@pytest.mark.parametrize("gap", [_MARKED_SKIPPED, _SET_ASIDE, _SHIPPED_FAILING],
                         ids=["marked skipped", "set aside", "shipped failing"])
def test_a_unit_test_that_fails_on_the_product_as_it_ships_is_a_known_defect(gap):
    assert verdict([_ASSUMED, gap]) == "delivered_with_known_defects"
    assert not is_blocking(gap)


def test_unit_tests_that_were_never_run_ship_with_cuts():
    assert verdict([_ASSUMED, _NONE_COLLECTED]) == "delivered_with_cuts"
    assert not is_blocking(_NONE_COLLECTED)


def test_notes_alone_still_ship_as_delivered():
    assert verdict([_ASSUMED]) == "delivered"
