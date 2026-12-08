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


def test_a_record_shaped_body_is_not_a_request_whose_fields_the_probe_varies():
    """Measured on one run: `NoteListResponse - the body of GET /notes: [{"id": 1, ...}]` held "body", its record was
    taken as a request body, and the probe sent `id` as the text "not-a-number" to a write that never accepts one."""
    from app.acceptance import edge_probe as ep

    lines = ic.parse(["AC-1 POST /notes -> 201", "AC-2 GET /notes -> 200"])[0]
    bodies = [{"title": "a", "body": "b"}, {"id": 1, "title": "a", "body": ""}]

    asked = [case["id"] for case in ep.edge_cases(lines, bodies)]

    assert any("with `title`" in name for name in asked)
    assert not any("with `id`" in name for name in asked)


def test_a_record_that_is_a_list_s_element_is_an_answer_so_it_comes_after_every_request_body():
    spec = SimpleNamespace(
        data_contracts=[
            'NoteListResponse - the body of `GET /notes`: a JSON array. Example: `[{"id": 1, "title": "a", "body": ""}]`.',
            'CreateNote (POST /notes request): {"title": "a", "body": "b"}',
        ],
        api_and_event_contracts=[],
    )

    assert ic.example_bodies(spec)[0] == {"title": "a", "body": "b"}
