"""A page line whose region is the page itself is named unchecked, never failed.

Measured on one release (hidden 9/9): the specification wrote `page / region "document"` for "no sideways
scrolling", the probe looked for a region of that name, and the delivery said the product does not keep its contract.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract as ic


def _the_check(line: str) -> ic.Check:
    checks, unread = ic.parse([line])
    assert unread == []
    return checks[0]


@pytest.mark.parametrize("name", ["document", "page", "body", "viewport", "Document"])
def test_the_whole_page_named_as_a_region_is_not_looked_for(name):
    check = _the_check(f'AC-11 page / region "{name}"')

    assert ic.why_a_bare_visit_cannot_check(check) != ""


@pytest.mark.parametrize("line", ['AC-1 page / region "Results"', 'AC-1 page / heading "Page"'])
def test_a_region_of_the_page_and_a_heading_are_still_looked_for(line):
    assert ic.why_a_bare_visit_cannot_check(_the_check(line)) == ""
