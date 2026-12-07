"""A contract line is read and checked whatever form a specification writes it in.

Measured on several runs of one day: `AC-3 GET /notes/:id -> 200 or 404`, `AC-4 PUT /notes/{id} -> 200 or 400/422 or
404` and `AC-5 DELETE /notes/:id -> 204 or 404` were each listed as "follows none of the contract's three forms" or "a
route with a parameter in it" - the routes the product's main criteria use went unchecked at every release.

Measured on a held-out run: `AC-10 GET /notes/{id} -> 200 | 404` and `AC-11 PUT /notes/{id} {...} -> 200 | 404` followed
none of the contract's forms, were set aside, and four lines went unchecked at release.

Measured on one hosted Rust run: the first specification wrote `AC-3 GET /notes/{id} -> 404 for an id no note has`;
told the line followed no form, the architect rewrote every line as `AC-1 route POST /notes -> 201`, after the review's
own examples (`page ...`, `command ...`). Sixteen lines, none read: the contract was empty, no probe asked a write, and
the product shipped accepting a title of spaces - a quality test lost.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract as ic


@pytest.mark.parametrize("line, method, path, statuses", [
    # Alternatives, with `or`, a slash or a pipe between them.
    ("AC-3 GET /notes/:id -> 200 or 404", "GET", "/notes/:id", (200, 404)),
    ("AC-4 PUT /notes/{id} -> 200 or 400/422 or 404", "PUT", "/notes/{id}", (200, 400, 422, 404)),
    ("AC-14 GET /health -> 200", "GET", "/health", (200,)),
    ("AC-10 GET /notes/{id} -> 200 | 404", "GET", "/notes/{id}", (200, 404)),
    ('AC-11 PUT /notes/{id} {"title": "string", "body": "string"} -> 200 | 404', "PUT", "/notes/{id}", (200, 404)),
    # A kind word before the method, or a reason after the status.
    ("AC-1 route POST /notes -> 201", "POST", "/notes", (201,)),
    ("AC-3 route GET /notes/{id} -> 404", "GET", "/notes/{id}", (404,)),
    ("AC-7 endpoint PUT /notes/{id} -> 422", "PUT", "/notes/{id}", (422,)),
    ("AC-3 GET /notes/{id} -> 404 for an id no note has", "GET", "/notes/{id}", (404,)),
    ("AC-7 POST /notes -> 400 or 422 when the title is missing or empty", "POST", "/notes", (400, 422)),
])
def test_the_line_is_read_as_its_check(line, method, path, statuses):
    checks, unreadable = ic.parse([line])

    assert unreadable == []
    assert [(c.criterion, c.method, c.path, c.statuses) for c in checks] == [(line.split()[0], method, path, statuses)]


def test_a_trailing_reason_is_kept_as_the_line_s_note():
    checks, _ = ic.parse(["AC-3 GET /notes/{id} -> 404 for an id no note has"])

    assert "no note has" in checks[0].note


@pytest.mark.parametrize("line", [
    "AC-1 route POST notes -> 201",          # no path
    "AC-1 reroute POST /notes -> 201",       # not a kind word on its own
])
def test_a_line_that_still_follows_no_form_stays_unreadable(line):
    checks, unreadable = ic.parse([line])

    assert checks == [] and len(unreadable) == 1


def test_a_route_with_a_parameter_is_probed_with_a_record_that_does_not_exist_when_a_4xx_is_allowed():
    checks, _ = ic.parse(["AC-5 DELETE /notes/:id -> 204 or 404", "AC-3 GET /notes/:id -> 200"])

    probed = ic.checkable(checks)

    assert [c.path for c in probed] == ["/notes/" + ic.A_RECORD_THAT_DOES_NOT_EXIST]
    spec = ic.playwright_checks(probed)
    assert "[204,404]" in spec.replace(" ", "") and "toContain(answer.status())" in spec


def test_a_bare_write_is_checked_when_its_refusal_is_allowed():
    checks, _ = ic.parse(["AC-13 POST /notes -> 201 or 400/422", "AC-1 POST /notes -> 201"])

    assert [c.line for c in ic.checkable(checks)] == ["AC-13 POST /notes -> 201 or 400/422"]
