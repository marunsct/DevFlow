"""A JSON body the specification writes after the write that sends it is a request example, whatever section holds
it and however its fields are written, and comes before the shapes of answers.

Measured on three runs:
- the contracts held only error bodies and the request bodies stood in the test cases (`PUT /notes/{id} with
  {"title": ...}`); the emptied-field probe found no title to empty and a hidden test failed;
- the criteria wrote `{"username": ..., "password": ...}` and the specification `{"title": "<string>"`; neither
  parsed and the probe asked no write;
- the specification wrote `POST /signup — request body: {"username": <string>, ...}`; the probes signed in as no one,
  every signed-in line answered 401, and the release called a product that passed every hidden test broken.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.acceptance import interface_contract as ic

SPEC = SimpleNamespace(
    data_contracts=['Error response body: {"detail": "Title is required"}'],
    api_and_event_contracts=['A missing note answers 404 with {"detail": "Note not found"}'],
    test_cases=['- AC-4: Setup: POST /notes {"title": "Old", "body": "old"}, extract id. Steps: PUT /notes/{id} with '
                '{"title": "Updated Title", "body": "Updated body"}. Assertions: status_code is 200.'],
    function_contracts=[],
)
LINES = ["- AC-1 POST /notes -> 201", "- AC-4 PUT /notes/{id} -> 200", "- AC-5 DELETE /notes/{id} -> 204"]
PROSE = SimpleNamespace(
    data_contracts=[], test_cases=[], function_contracts=[],
    api_and_event_contracts=['POST /items with {"title": "<string>" after signin returns 201 with body {"id": 1}',
                             'PATCH /items/{id} with {"done": true}'],
    acceptance_criteria=['AC-9 POST /signup with {"username": ..., "password": ...} answers 201'],
)
SIGN_UP = ('POST /signup — request body: {"username": <string>, "password": <string>}. Missing fields returns 400 with '
           '{"error": "missing fields"}.')
SIGN_IN = 'POST /signin — request body: {"username": <string>, "password": <string>}. Success returns 200 with {"token": <string>}.'


def _spec(*lines: str) -> SimpleNamespace:
    return SimpleNamespace(api_and_event_contracts=list(lines))


def test_the_bodies_sent_by_writes_come_first():
    bodies = ic.example_bodies(SPEC)
    assert bodies[0] == {"title": "Old", "body": "old"}
    assert {"title": "Updated Title", "body": "Updated body"} in bodies
    # An error reply naming no field a request names is not kept at all once a request example is known (LF.2211).
    assert {"detail": "Title is required"} not in bodies


def test_with_them_every_write_is_probed_with_the_title_emptied():
    checks, _ = ic.parse(LINES)
    fields = ic.fields_refused_when_empty(["A title that is missing or empty is refused with 400 or 422"])
    asked, _ = ic.emptied_field_checks(checks, ic.example_bodies(SPEC), fields)
    assert {(c.method, c.emptied) for c in asked} >= {("POST", "title"), ("PUT", "title")}


def test_bodies_prose_writes_are_read_as_their_fields():
    bodies = ic.example_bodies(PROSE)
    assert {"title": "example"} in bodies
    assert {"username": "example", "password": "example"} in bodies
    assert {"done": True} in bodies


def test_with_them_the_refused_fields_are_probed():
    checks, _ = ic.parse(["- AC-9 POST /signup -> 201", "- AC-12 POST /items -> 201"])
    fields = ic.fields_refused_when_empty(["A missing or empty username or password is refused with 400 or 422",
                                           "A missing or empty title is refused with 400 or 422"])
    asked, _ = ic.emptied_field_checks(checks, ic.example_bodies(PROSE), fields)
    assert {c.emptied for c in asked} >= {"title", "username", "password"}


def test_a_body_after_a_dash_and_its_label_is_read_with_placeholder_fields():
    assert {"username": "example", "password": "example"} in ic.example_bodies(_spec(SIGN_UP))


def test_a_body_written_straight_after_its_write_is_still_read():
    bodies = ic.example_bodies(_spec('POST /notes with {"title": "Buy milk"} returns 201 with {"id": 1}.'))

    assert bodies[0] == {"title": "Buy milk"}


def test_an_answer_body_after_a_status_is_not_read_as_a_request():
    assert not [m for m in ic._A_WRITE_WITH_ITS_BODY.finditer('POST /signup returns 409 with {"error": "taken"}')]  # noqa: SLF001


def test_the_probe_signs_in_with_the_body_the_specification_wrote():
    checks, _ = ic.parse(["AC-1 POST /signup -> 201", "AC-2 POST /signin -> 200", "AC-3 POST /items -> 201"])

    plan = ic.sign_in_plan(checks, ic.example_bodies(_spec(SIGN_UP, SIGN_IN)))

    assert plan is not None
    assert plan["signup"] == "/signup" and plan["signin"] == "/signin"
    assert set(plan["body"]) == {"username", "password"}


def test_a_placeholder_secret_is_sent_as_one_a_sign_up_with_rules_accepts():
    checks, _ = ic.parse(["AC-1 POST /signup -> 201", "AC-2 POST /signin -> 200"])

    secret = ic.sign_in_plan(checks, ic.example_bodies(_spec(SIGN_UP)))["body"]["password"]

    assert secret != "example"
    assert len(secret) >= 12
    assert any(c.isupper() for c in secret) and any(c.isdigit() for c in secret) and any(not c.isalnum() for c in secret)


def test_a_secret_the_specification_gave_is_kept():
    checks, _ = ic.parse(["AC-1 POST /signup -> 201", "AC-2 POST /signin -> 200"])

    plan = ic.sign_in_plan(checks, [{"username": "ana", "password": "correct horse"}])

    assert plan["body"]["password"] == "correct horse"
