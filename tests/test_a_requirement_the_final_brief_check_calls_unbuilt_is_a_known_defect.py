"""The final check of the last sprint against the brief names a requirement it finds unbuilt: a known defect, not a block.

Replayed on stored runs (gate replay, 2026-12-16): where this check was the only gap that blocked, 1 of 9 runs lost a
hidden or quality test, against a base rate of 17%; the three runs it held in the last two batches lost nothing. It is
named to the reader and the product reads "delivered with known defects".
"""
from __future__ import annotations

import pytest

from app import completion_verdict as cv

UNBUILT = ("An escalation left this open{dr}: The last sprint was accepted, but the brief has a requirement this run "
           "never built.\n\nMUST FIX - the last sprint is accepted and the brief is not delivered.")


@pytest.mark.parametrize("dr", ["", " (DR-11)", " (DR-12)"])
def test_the_unbuilt_requirement_gap_is_a_known_defect_not_a_block(dr):
    gap = UNBUILT.format(dr=dr)
    assert cv.is_a_known_defect(gap)
    assert cv.verdict([gap]) == cv.DELIVERED_WITH_KNOWN_DEFECTS


def test_a_gap_that_says_the_product_itself_fails_still_blocks():
    gap = "At release the stranger replay fails: the product's install fails on a fresh checkout of what ships: `npm ci` exited 1"
    assert cv.verdict([gap]) == cv.NOT_DELIVERABLE
