"""A brief shows the acceptance criteria it gives a run, and how much it leaves the run to guess, before the run starts.

The start page said nothing of what a run would be held to until the run had written its suite, an hour in (plan
BG.10). The numbering is deterministic - no model call - so the page shows it while the brief is being written, with
the criteria no interface line speaks to and the brief's vague phrases (plan IN.2).
"""

from __future__ import annotations

from pathlib import Path

from app.acceptance.ambiguity import criteria_without_an_interface_line, interface_lines, vague_phrases
from app.acceptance.criteria import number

ROOT = Path(__file__).resolve().parent.parent

BRIEF = """# Notes

## Features
- Add a note with a title
- List every note, newest first
- Delete a note

## Out of scope
- Sharing notes
"""


def test_the_brief_s_criteria_as_the_run_will_number_them(client):
    body = client.post("/api/runs/preview", json={"brief": BRIEF}).json()

    assert body["from_brief"] is True
    assert [(c["id"], c["text"]) for c in body["criteria"]] == [
        ("AC-1", "Add a note with a title"), ("AC-2", "List every note, newest first"), ("AC-3", "Delete a note"),
    ]


def test_a_brief_that_lists_too_few_says_the_intake_will_name_them(client):
    body = client.post("/api/runs/preview", json={"brief": "Build a notes app people like."}).json()
    body.pop("fit")  # the brief's size, read in its own test (launch plan L3)
    assert body == {"criteria": [], "from_brief": False, "without_an_interface_line": [], "vague_phrases": [],
                    "stack_support": None}


# --- what the brief leaves the run to guess -------------------------------------------------------------------------

AMBIGUOUS = """# Notes
## Requirements
- Add a note with a title
- Search notes by word
- Export everything as a backup
## Interface
- `POST /notes` with `{"title": ...}` answers 201 with the note.
- `GET /notes?q=word` answers 200 with the notes whose title has the word.
## Constraints
- A modern, user-friendly design that works properly
"""


def test_a_criterion_no_interface_line_speaks_to_is_named():
    criteria = number(AMBIGUOUS)

    assert [c.text for c in criteria][:3] == ["Add a note with a title", "Search notes by word", "Export everything as a backup"]
    assert criteria_without_an_interface_line(AMBIGUOUS, criteria) == ["AC-3"]
    assert len(interface_lines(AMBIGUOUS)) == 2


def test_a_brief_with_no_interface_section_leaves_every_criterion_to_a_guess():
    brief = (ROOT / "tests" / "brief_medium.md").read_text()
    criteria = number(brief)
    assert len(criteria_without_an_interface_line(brief, criteria)) == len(criteria)


def test_vague_phrases_are_listed_once_each():
    assert vague_phrases(AMBIGUOUS) == ["modern", "user-friendly", "properly"]


def test_the_preview_route_answers_them(client):
    body = client.post("/api/runs/preview", json={"brief": AMBIGUOUS}).json()
    assert body["without_an_interface_line"] == ["AC-3"] and body["vague_phrases"] == ["modern", "user-friendly", "properly"]
