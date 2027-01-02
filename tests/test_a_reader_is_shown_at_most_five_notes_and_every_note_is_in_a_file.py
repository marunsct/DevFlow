"""A reader is shown at most five delivery notes, ranked by kind; every note is in a file the notes name (C3).

Fable review 2026-12-16, C3: a median of 11.5 notes a run (13 on plain "delivered"), and 121 escalation notes in 50
runs from a check measured false, so the one note that mattered was read among a dozen. A run of the product that
failed is shown first, then cuts and known defects, then proofs not made, then other facts; a note read from documents
or judged by a review is never shown. Nothing is dropped: the file lists every note.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest

from app.acceptance import suite
from app.graph import terminal_state
from app.sprint import product_archive

PROBE = "At release a harness probe still finds: a write accepts a field the specification does not allow"
CUT = "AC-4 ships deferred, unproven by the suite: needs a person to judge the file"
KNOWN = "At release the product does not keep its interface contract: GET /items/9 answered 200 where 404 is written"
UNIT = "2 unit test(s) were set aside, not raised as defects: each failed beside a green locked suite"
UNCHECKED = "3 line(s) of the interface contract were not checked at release"
FACT = "The product serves through a development server"
ESCALATION = ("An escalation left this open: Design review left open: The specification says a title is optional "
              "where the brief says it is required")
ASSUMED = "Assumed at intake where the brief does not say: which of 400 and 422? -> as the brief states it."
LOCKED_OPEN = "The suite was locked with this still open: AC-6 expects a name the package does not expose"
EVERY = "DELIVERY-NOTES-ALL.md"


def test_a_held_release_shows_five_notes_ranked_by_kind_and_names_the_file_for_the_rest(tmp_path):
    terminal_state.mark(tmp_path, status="completed", reason="a probe still finds a defect", gaps=[PROBE],
                        notes=[ESCALATION, FACT, UNCHECKED, ASSUMED, CUT, LOCKED_OPEN, UNIT, KNOWN])

    written = json.loads((tmp_path / terminal_state.MARKER).read_text())

    assert written["shown"][:5] == [PROBE, UNIT, CUT, KNOWN, UNCHECKED]  # a failing unit test is named before other open points (LF.2589)
    assert len(written["shown"]) == 6 and EVERY in written["shown"][5] and "4" in written["shown"][5]


def test_every_note_shown_or_not_is_in_the_file(tmp_path):
    notes = [ESCALATION, FACT, UNCHECKED, ASSUMED, CUT, LOCKED_OPEN, UNIT, KNOWN]

    terminal_state.mark(tmp_path, status="completed", reason="a probe still finds a defect", gaps=[PROBE], notes=notes)

    page = (tmp_path / EVERY).read_text()
    assert all(note in page for note in [PROBE, *notes])


def test_a_note_judged_by_a_review_is_never_shown_even_when_it_is_the_only_one(tmp_path):
    terminal_state.clear(tmp_path, notes=[ESCALATION, ASSUMED])

    written = json.loads((tmp_path / terminal_state.NOTES).read_text())

    assert ESCALATION not in written["shown"] and ASSUMED not in written["shown"]
    assert len(written["shown"]) == 1 and EVERY in written["shown"][0]
    assert ESCALATION in (tmp_path / EVERY).read_text()


def test_a_release_with_five_notes_or_fewer_of_the_shown_kinds_shows_them_all_and_no_pointer(tmp_path):
    terminal_state.clear(tmp_path, notes=[CUT, FACT])

    written = json.loads((tmp_path / terminal_state.NOTES).read_text())

    assert written["shown"] == [CUT, FACT]


@pytest.fixture
def _no_pack(monkeypatch):
    monkeypatch.setattr("app.stacks.contract.the_pack", lambda root: None)
    monkeypatch.setattr("app.tools.repository.pinned_project_directory", lambda root: "app")
    monkeypatch.setattr(suite, "last_result", lambda repo: {"ran": False})


def test_the_handover_of_an_earlier_run_shows_five_notes_and_its_archive_holds_every_note(tmp_path, _no_pack):
    cuts = [f"AC-{n} ships deferred, unproven by the suite: it needs a mail server" for n in (3, 7)]
    notes = [*cuts, KNOWN, UNIT, UNCHECKED, FACT, "The product writes its data to the folder it starts in", ESCALATION,
             ASSUMED]
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "server.py").write_text("print('hi')\n")
    (tmp_path / terminal_state.NOTES).write_text(json.dumps({"deliverable": True, "status": "completed",
                                                             "notes": notes}))

    archive = zipfile.ZipFile(io.BytesIO(product_archive.build(tmp_path, "run-1")))

    page = archive.read("run-1/HANDOVER.md").decode()
    limits = page.split("## Known limits")[1].split("## Where the rest is")[0]
    listed = page.split("## What was cut and why")[1].split("## How to run")[0] + limits
    shown = [line for line in listed.splitlines() if line.startswith("- ") and EVERY not in line]
    assert len(shown) == 5 and ESCALATION not in page
    assert EVERY in limits
    every = archive.read(f"run-1/{EVERY}").decode()
    # The two cuts differ only in their criterion: one line naming both.
    assert all(note in every for note in notes[2:]) and cuts[0] in every and "AC-7" in every
