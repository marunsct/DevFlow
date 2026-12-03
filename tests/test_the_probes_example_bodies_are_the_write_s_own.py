"""The example bodies the body probes send are the write's own request bodies, never an error's answer.

Measured on one run: the specification wrote a write's body only as a typed shape (`{name: string, site: string}`),
and every literal object in that entry was an error's answer ("Returns 400 with {"error": "Invalid JSON"} when
request body is not valid JSON"). Those answers became the probes' examples, every field the write takes went
unasked, and a field of the wrong type the product turned into text shipped as "delivered". On another, four bodies
the test cases wrote filled the cap, and the specification's whole example - the only one carrying the record's date -
was dropped, so no probe sent a date at all.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.acceptance import interface_contract as ic

TYPED = SimpleNamespace(
    data_contracts=[
        "PlantRecord (stored): id - integer, required, example: 1. name - text, required, example: \"Fern\".",
        "CreatePlantRequest (POST /api/plants body): name - string, required, 1-200 characters, example: \"Fern\". "
        "site - string, required, must start with \"https://\", example: \"https://plants.example.org/fern\". "
        "group - string, optional, example: \"shade\" or omitted.",
    ],
    api_and_event_contracts=[
        "POST /api/plants -> 201\n"
        "  Request body: {name: string, site: string, group?: string}\n"
        "  Response body on success: {id: number, name: string, site: string, group: string|null}\n"
        "  Returns 400 with {\"error\": \"Invalid JSON\"} when request body is not valid JSON\n"
        "  Returns 422 with {\"errors\": [{\"field\": \"name\", \"message\": \"Name is required\"}]} when name is empty",
    ],
)


def test_a_typed_request_shape_is_the_first_example_filled_from_its_fields_own_examples():
    bodies = ic.example_bodies(TYPED)

    assert bodies[0] == {"name": "Fern", "site": "https://plants.example.org/fern", "group": "shade"}


def test_an_error_s_answer_is_never_taken_before_a_request_body():
    bodies = ic.example_bodies(TYPED)

    first_error = next(i for i, b in enumerate(bodies) if "error" in b or "errors" in b) if any(
        "error" in b or "errors" in b for b in bodies) else len(bodies)
    first_request = next(i for i, b in enumerate(bodies) if "site" in b)
    assert first_request < first_error


def test_a_body_bringing_a_field_no_earlier_one_has_is_kept_within_the_cap():
    spec = SimpleNamespace(
        data_contracts=['MeasurementCreate (request body for POST /measurements): value (float, required), unit (str), '
                        'taken_on (str, optional, YYYY-MM-DD). Example: {"value": 4.5, "unit": "kg", "taken_on": '
                        '"2024-03-09"}.'],
        api_and_event_contracts=[],
        test_cases=['AC-1: POST /measurements with {"value": 3.0, "unit": "kg"}, status 201.',
                    'AC-2: POST /measurements with {"value": 0, "unit": "kg"}, status 422.',
                    'AC-3: POST /measurements with {"value": -2.0, "unit": "kg"}, status 422.',
                    'AC-4: POST /measurements with {"value": 1.0}, status 422.'],
    )

    bodies = ic.example_bodies(spec)

    assert {"value": 4.5, "unit": "kg", "taken_on": "2024-03-09"} in bodies
    assert bodies[0] == {"value": 3.0, "unit": "kg"}  # a body a write was written with stays first
    assert len(bodies) == ic.MOST_EXAMPLE_BODIES


def test_a_shape_naming_a_type_that_is_no_plain_one_gives_no_body():
    spec = SimpleNamespace(data_contracts=[], api_and_event_contracts=[
        "POST /api/plants -> 201\n  Request body: {name: string, planted: Season}"])

    assert ic.example_bodies(spec) == []
