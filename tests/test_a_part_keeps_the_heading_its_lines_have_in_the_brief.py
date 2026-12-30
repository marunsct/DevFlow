"""A part of a cut brief keeps each line it takes from the brief under the heading that line has there.

Measured on a capability run with the chained-parts switch on: the model's cut put the brief's interface lines for the
second part (its list and reminder routes) into that part without the "Interface" heading above them, so the fit check
read the part as having no interface section ("every route, page or command is the run's guess"), refused the cut,
and the brief was built whole.
"""
from __future__ import annotations

import json

from app.acceptance.ambiguity import interface_lines
from app.graph import chained_parts, run_fit

BRIEF = """--- Document 1 ---
# Notes service

## Interface
- `POST /notes` with `{"title"}` answers 201 with the note.
- `GET /notes/{id}` answers the note, or 404.
- `GET /notes` lists the notes, newest first.

## Acceptance Criteria
1. A note is stored and read back by its id.
2. The list holds every note, newest first.
"""

FIRST = """## Interface
- `POST /notes` with `{"title"}` answers 201 with the note.
- `GET /notes/{id}` answers the note, or 404.

## Acceptance Criteria
1. A note is stored and read back by its id."""

#: The second part as the model wrote it: the brief's lines, with neither of their headings.
SECOND = """- `GET /notes` lists the notes, newest first.
2. The list holds every note, newest first."""


def _reply() -> str:
    return json.dumps({"parts": [
        {"title": "Stored notes", "text": FIRST, "freezes": "POST /notes and GET /notes/{id} as listed"},
        {"title": "The list", "text": SECOND, "freezes": ""},
    ]})


def test_a_cut_whose_later_part_left_out_the_interface_heading_is_taken():
    cut = chained_parts.cut(BRIEF, lambda prompt: _reply(), fit_of=run_fit.assess)

    assert cut.why_not == ""
    assert len(cut.parts) == 2


def test_the_later_part_s_brief_names_its_routes_under_an_interface_heading():
    cut = chained_parts.cut(BRIEF, lambda prompt: _reply(), fit_of=run_fit.assess)

    assert interface_lines(chained_parts.brief_of(cut.parts, 1))[:1] == ["- `GET /notes` lists the notes, newest first."]
