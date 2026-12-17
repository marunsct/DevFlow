"""A length rule a hard-wrapped brief breaks across a line still holds its field.

Measured: a brief said "a message may be at most 280 characters (exactly 280 is fine)", wrapped after "280". Each line
was read as its own clause, so the number and its unit were never read together; the release's round-trip probe took
the brief to set no limit on `message`, called the product's 280-character refusal a defect, and a product that kept the
brief's limit, and passed every hidden test, was held as not deliverable.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import round_trip_probe as rp

LINES = ["AC-1 POST /api/entries -> 201", "AC-2 GET /api/entries -> 200"]
BODIES = [{"name": "Ann", "message": "a lovely stay"}]


@pytest.mark.parametrize("brief", [
    "An entry needs a name and a message: one that is empty is refused, and a message may be at most 280\n"
    "characters (exactly 280 is fine).",
    "An entry needs a name and a message: one that is empty is refused, and a message may be\nat most 280 characters.",
    "An entry needs a name and a message: one that is empty is refused, and a message may be at most\n  280 characters.",
])
def test_the_round_trip_probe_holds_a_field_to_a_limit_the_brief_wraps_across_a_line(brief):
    cases, _, _ = rp.round_trip_cases(ic.parse(LINES)[0], BODIES, [brief])

    kept_whole = [c for c in cases if c["kind"] == "kept_whole"]
    assert [c["held"] for c in kept_whole] == [["message"]]


def test_a_limit_the_specification_shares_with_a_wrapped_brief_is_not_named_as_the_specification_s_own():
    brief = ["Each review has a title and a comment; a comment may be at most 280\ncharacters."]
    specification = ["`comment`: string, required, at most 280 characters."]

    assert ic.limits_only_the_specification_sets(specification, [{"title": "Fine", "comment": "a lovely stay"}],
                                                 brief) == []


@pytest.mark.parametrize("text, held", [
    # lines that each begin a field of their own are not one sentence
    ("title: at most 200 characters\nbody: free text", ["title"]),
    ("- title at most 200 characters\n- body any length", ["title"]),
    ("1. title at most 200\n2. body any length", []),
    # a blank line ends a paragraph
    ("the body may be long and the title at most\n\n200 characters", []),
])
def test_lines_that_are_not_one_wrapped_sentence_stay_apart(text, held):
    assert ic.fields_held_to_a_ceiling([text], ["title", "body"]) == held
