"""The specification and the builders are told what a value's type rules out, and that a text file's byte order mark
is not part of its text.

Measured in one release-candidate batch: three products lost an edge their brief only implied - a list and an object
taken as text fields by a service that refuses invalid input, the 31st of a 30-day month taken as a date, and a
spreadsheet export's byte order mark kept in a command-line tool's first column name. The specification typed the
date as free text, listed none of these failures, and the builders were told only "a field of the wrong type".
"""
from __future__ import annotations

import re

from app.agents import lean_fixer, specialists
from app.agents.principal_architect import TechnicalSpecificationOutput
from app.plugins.seed import SEED_INSTRUCTIONS

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def test_the_specification_s_error_catalogue_lists_values_a_type_rules_out():
    said = TechnicalSpecificationOutput.model_json_schema()["properties"]["error_catalogue"]["description"]

    assert "a list or an object where one value is due" in said
    assert "calendar date that does not exist" in said and "typed as a date" in said
    assert "byte order mark" in said
    assert not BANNED.search(said)


def test_the_specification_is_told_that_refusing_such_a_value_adds_no_rule_the_brief_does_not_state():
    """Measured later: 14 of 18 specifications whose product was asked for a list or an object said it was accepted
    and stored as empty text, the brief stating no rule for that field, and the tests locked on that."""
    said = TechnicalSpecificationOutput.model_json_schema()["properties"]["error_catalogue"]["description"]

    assert "the field's type states it" in said
    assert "never that it is accepted, stored as empty text or converted" in said
    assert not BANNED.search(said)


def test_the_backend_builder_refuses_a_value_its_field_cannot_hold_and_never_converts_it():
    prompt = specialists._ROLE_DESCRIPTIONS["backend"]

    assert "a list or an object where one value is due" in prompt
    assert "calendar date that does not exist" in prompt and "never converted to fit" in prompt
    assert not BANNED.search(specialists.REFUSE_WHAT_IT_CANNOT_USE)


def test_the_backend_builder_and_its_fixer_drop_a_text_file_s_byte_order_mark():
    prompt = specialists._ROLE_DESCRIPTIONS["backend"]
    fixer = lean_fixer._role_rules("backend")

    for told in (prompt, fixer):
        assert "byte order mark" in told and "not part of its text" in told
        assert "a list or an object where one value is due" in told
    assert not BANNED.search(specialists.A_TEXT_FILE_S_ENCODING_MARK)


def test_each_launch_language_says_how_it_reads_a_file_with_the_mark():
    python, node = SEED_INSTRUCTIONS["python"], SEED_INSTRUCTIONS["node"]

    assert "utf-8-sig" in python and "byte order mark" in python
    assert "\\uFEFF" in node and "byte order mark" in node
    assert not BANNED.search(python) and not BANNED.search(node)
