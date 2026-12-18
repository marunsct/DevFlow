"""A behaviour named inside a list headed "no ..." is kept out, however far its "no" is.

Measured: "no timestamps, tags, authorship, version or soft-delete fields reach the wire" was read as the
specification adding soft delete; the design was sent back for it and the delivery verdict still named it.
"""
import pytest

from app.agents.held_to_the_brief import in_the_specification_s_prose

BRIEF = "A small service that stores short notes."


@pytest.mark.parametrize("sentence", [
    "Exactly these three keys - no timestamps, tags, authorship, version or soft-delete fields reach the wire.",
    "The record has no owner name, creation date, colour label, pin flag or soft delete.",
])
def test_a_listed_behaviour_the_sentence_rules_out_is_not_added(sentence):
    assert in_the_specification_s_prose({"data_contracts": [sentence]}, BRIEF) == []


@pytest.mark.parametrize("sentence", [
    "There is no paging of any kind in this first release of the service, and soft delete hides a removed row.",
    "No paging, sorting or filtering is offered by this service at all; a removed row is kept by soft delete.",
])
def test_a_behaviour_stated_after_an_unrelated_denial_is_still_added(sentence):
    assert [what for what, _ in in_the_specification_s_prose({"data_contracts": [sentence]}, BRIEF)] == ["soft delete"]
