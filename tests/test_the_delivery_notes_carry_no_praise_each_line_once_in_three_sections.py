"""The delivery notes carry no praise as an open problem, each line once, in three sections.

Measured on the releases of one frozen version: one run shipped five remarks of the suite's review as "locked with this
still open" that were praise ("This is comprehensive and well-designed", "No issue here"); another repeated one
deferral sentence for fourteen criteria; a full-stack run's one gating finding was the third of eleven notes.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.acceptance import suite
from app.graph import terminal_state

_CAPTURED = json.loads((Path(__file__).parent / "captured" / "suite-review-remarks-shipped-as-open.json").read_text())
_REMARKS = _CAPTURED["remarks"]
#: Read by hand: the remarks that name something the suite does not prove.
_FINDINGS = {0, 6, 7, 8, 14, 15}


def test_only_the_remarks_that_name_a_shortcoming_are_findings():
    from app.delivery_notes import is_a_finding

    found = {i for i, remark in enumerate(_REMARKS) if is_a_finding(remark)}

    assert found == _FINDINGS


def test_the_release_names_no_praise_as_an_open_problem(tmp_path):
    kept = suite.open_problems_still_true(tmp_path, _REMARKS)

    assert kept == [_REMARKS[i] for i in sorted(_FINDINGS)]


def test_lines_that_differ_only_in_their_criterion_are_one_line_naming_each():
    from app.delivery_notes import collapsed

    why = "ships deferred, unproven by the suite: its tests are written when a later sprint starts"

    lines = collapsed([f"AC-5 {why}", f"AC-6 {why}", "Assumed at intake: x", f"AC-19 {why}", "Assumed at intake: x"])

    assert lines == [f"AC-5 {why} (the same for AC-6, AC-19)", "Assumed at intake: x"]


def test_a_delivered_product_s_notes_are_written_in_three_sections(tmp_path):
    cut = "AC-4 ships deferred, unproven by the suite: needs a person to judge the file"
    gating = ("A review finding filtered below its severity is still open at release (milestone review, [major], "
              "recorded minor): the page's unit tests never run.")
    skipped = ("1 unit test(s) were set aside, not raised as defects: each was marked skipped in its own file: "
               "tests/test_timing.py::test_tokens_expire.")
    assumed = "Assumed at intake where the brief does not say: which of 400 and 422? -> as the brief states it."

    terminal_state.clear(tmp_path, notes=[assumed, cut, gating, skipped, assumed])

    written = json.loads((tmp_path / terminal_state.NOTES).read_text())
    assert written["sections"] == {"cuts": [cut], "open_risks": [gating, skipped], "informational": [assumed]}
    assert written["notes"].count(assumed) == 1
