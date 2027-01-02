"""A review finding is answered by a later review only when the product is known to have changed between them.

Found in a review of the code: where git could not say what the product's files were, the product counted as changed,
and every finding of an earlier review read as answered.
"""
from __future__ import annotations

import pytest

from app.sprint.review_rounds import from_the_last_review, mark

FINDINGS = [{"round": 1, "title": "a sum is wrong"}]


@pytest.mark.parametrize("first, second, still_open", [
    ("one product", "another product", False),
    ("one product", "one product", True),
    ("", "another product", True),
    ("one product", "", True),
])
def test_a_finding_stands_unless_the_product_is_known_to_have_changed(first, second, still_open):
    reviews = [mark(FINDINGS, 1, first), mark(FINDINGS, 1, second)]

    assert from_the_last_review(FINDINGS, reviews) == [still_open]
