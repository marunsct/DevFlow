"""Adopted advice sent back as not built is declined, not built, when it contradicts the brief or the specification
(LF.1761).

Measured on one run: the database adviser said the list of notes keeps no order ("the brief does not specify sort
order"); the architect adopted it while four other sections and a recorded decision returned the list in ascending id
order, the design review left the contradiction open, and the code followed the contract. Sent back as not built, the
lead was told only how to decline an item that "no longer holds" and planned to build it - to take the sort out of a
product whose contract and unit tests sort - beside a second item that would have given two notes the same id. Nothing
built it, and the release shipped it as an open gap. A decline names what the item contradicts and goes to the
decision log; the item is then neither sent back again nor a gap.
"""
from __future__ import annotations

import re

from app.agents.advice_review import declined_with_a_reason, send_back_text

NOT_BUILT = ("[database specialist] not built: DB-10: getNotes() sorts the notes by id ascending, contradicting the "
             "advice to use natural array order.")


def test_the_lead_is_told_to_decline_an_item_that_contradicts_the_brief_or_the_specification():
    told = send_back_text([NOT_BUILT]).lower()

    assert "contradicts the brief" in told
    assert "the specification decides elsewhere" in told
    assert "not built" in told


def test_a_decline_naming_the_contract_it_contradicts_counts_as_declined():
    line = "DB-10 -> declined: it contradicts the interface contract and ADR-07, which return notes in ascending id order"

    assert set(declined_with_a_reason([line], ["DB-10"])) == {"DB-10"}


def test_the_rule_names_no_product_word():
    banned = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

    assert not banned.search(send_back_text([NOT_BUILT]).replace(NOT_BUILT, ""))
