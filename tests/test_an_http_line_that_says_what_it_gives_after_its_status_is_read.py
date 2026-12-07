"""An HTTP contract line that says what it gives after its status is read, with that text as its note.

Measured on one PHP run: five lines were written `AC-7 POST /notes -> 201 application/json` and `AC-9 GET /notes -> 200
ordered by id ASC`; each followed no form, so nothing checked them and the architect's review raised a major finding.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract as ic


@pytest.mark.parametrize(("line", "method", "path", "statuses"), [
    ("AC-7 POST /notes -> 201 application/json", "POST", "/notes", (201,)),
    ("AC-9 GET /notes -> 200 ordered by id ASC", "GET", "/notes", (200,)),
    ('AC-8 POST /notes -> 201 {"id": <integer>, "title": <string>}', "POST", "/notes", (201,)),
    ("AC-4 POST /notes -> 400 or 422", "POST", "/notes", (400, 422)),
], ids=["a content type", "an ordering", "a body shape", "a second status after or"])
def test_what_follows_the_status_is_a_note_and_the_line_is_read(line, method, path, statuses):
    [check], unread = ic.parse([line])

    assert not unread
    assert (check.method, check.path, check.statuses) == (method, path, statuses)
