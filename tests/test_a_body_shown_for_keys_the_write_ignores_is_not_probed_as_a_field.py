"""A body an example gives to show that unknown keys are ignored does not make its extra key a field to probe.

Measured on one run: the specification gave `POST /notes with extra keys in the request body (e.g. {"title": "T",
"body": "B", "extra": 1})` as accepted, the edge probe sent the text "not-a-number" as `extra`, the product (rightly)
ignored it, and the run reported a defect no change could clear while two fixes broke tests that asserted the rule.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.acceptance import interface_contract as ic

SPEC = SimpleNamespace(
    data_contracts=['NoteIn (POST /notes body): {"title": "T", "body": "B"}'],
    api_and_event_contracts=[
        'POST /notes with extra keys in the request body (e.g. {"title": "T", "body": "B", "extra": 1}): accepted, '
        'the extra key is ignored.',
    ],
)


def test_the_key_a_line_shows_as_ignored_is_not_a_field_of_any_example():
    bodies = ic.example_bodies(SPEC)

    assert bodies
    assert all("extra" not in body for body in bodies)


def test_the_criteria_s_own_example_of_extra_keys_is_read_the_same_way():
    bodies = ic.example_bodies(SPEC, ['POST /notes with {"title": "First", "body": "Body one", "extra": 1, "id": 999} '
                                      'ignores the additional fields and answers 201'])

    assert all("extra" not in body and "id" not in body for body in bodies)


def test_a_body_with_no_word_of_extras_keeps_all_its_keys():
    spec = SimpleNamespace(data_contracts=[], api_and_event_contracts=['POST /notes with {"title": "T", "tag": "x"}'])

    assert ic.example_bodies(spec)
    assert all(set(body) == {"title", "tag"} for body in ic.example_bodies(spec))
