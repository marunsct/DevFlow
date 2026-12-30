"""A fix that answers a harness probe's finding stays over the unit tests it broke, which are raised to be brought up to date.

Measured on a notes service (9 of 9 hidden tests, "not deliverable"): the edge probe found `POST /notes` taking a list
sent as `body` with 201 and storing it as "". Two fixes made the product refuse it, the probe asked again found nothing,
and each fix was reverted for one unit test - "POST /notes with a non-string body field stores \"\" and answers 201" -
that pinned the very answer the fix replaced. The release then blocked on the same finding. Across the week 29 of 133
fixes of probe findings were reverted for the product's own unit tests.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app import ci
from app.acceptance import edge_probe
from app.graph import engineering

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PINNED = "tests/notes.test.js › POST /notes with a non-string body field stores an empty text and answers 201"
CASE = {"method": "POST", "shown": "/notes", "what": "with `body` sent as a list"}
FINDING = (CASE, {"status": 201})
DESCRIPTION = (f"{edge_probe.EDGE_CASES_FAILED} `POST /notes` with `body` sent as a list was answered 201 and stored "
               "as \"\". A value a field cannot hold is refused with a 4xx wherever the contract refuses invalid input.")


def _snapshot(unit, acceptance="passed"):
    return ci.Snapshot(label="s", unit=unit, unit_ran=True, acceptance={"[AC-1] creates a note": acceptance},
                       acceptance_ran=True)


BEFORE = _snapshot({PINNED: "passed", "tests/notes.test.js › lists notes": "passed"})
AFTER = _snapshot({PINNED: "failed", "tests/notes.test.js › lists notes": "passed"})


def _after_the_fix(monkeypatch, root, *, found_now, after=AFTER, description=DESCRIPTION):
    """The fix measured; the edge probe, asked again of the fixed product in the sandbox, finds `found_now`."""
    monkeypatch.setenv("EDGE_PROBE", "on")
    monkeypatch.setattr(edge_probe, "edge_errors", lambda _root, runner=None: found_now)
    monkeypatch.setattr(engineering, "ci_applies", lambda _: True)
    monkeypatch.setattr(ci, "load", lambda _root, _which: BEFORE)
    monkeypatch.setattr(ci, "take", lambda _root, _label: after)
    monkeypatch.setattr(ci, "save", lambda _root, _snap, **_kw: None)
    monkeypatch.setattr(ci, "commit", lambda _root, _message: "c0ffee")
    reverted = []
    monkeypatch.setattr(ci, "revert_to", lambda _root, base: reverted.append(base) or True)
    broke = engineering.after_a_fix(str(root), "abc", "defect_fix_2_0", description)
    return broke, reverted


def test_a_fix_the_probe_no_longer_finds_fault_with_stays_over_the_unit_test_it_broke(monkeypatch, tmp_path):
    assert _after_the_fix(monkeypatch, tmp_path, found_now=[]) == ([], [])


def test_the_unit_test_is_raised_saying_the_probe_s_finding_is_answered_and_the_test_is_out_of_date(
        monkeypatch, tmp_path):
    from app.graph import workflow

    _after_the_fix(monkeypatch, tmp_path, found_now=[])
    [defect] = workflow._the_unit_tests_a_kept_fix_broke(
        {"repository": SimpleNamespace(root_path=str(tmp_path))})["review_defects"]

    assert defect.description.startswith(f"Regression: `unit: {PINNED}` passed before")
    said = defect.actual_behavior
    assert "harness's own check" in said and "out of date" in said and "the brief" in said
    assert "locked acceptance test" not in said and "same moment" not in said
    text = " ".join([defect.description, said, defect.expected_behavior])
    assert not BANNED.search(text)


def test_a_fix_the_probe_still_finds_fault_with_is_reverted(monkeypatch, tmp_path):
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, found_now=[FINDING])
    assert broke == [f"unit: {PINNED}"] and reverted == ["abc"]


@pytest.mark.parametrize("found_now", [None], ids=["the probe cannot run"])
def test_a_probe_that_cannot_run_keeps_nothing(monkeypatch, tmp_path, found_now):
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, found_now=found_now)
    assert broke == [f"unit: {PINNED}"] and reverted == ["abc"]


def test_a_fix_of_a_defect_no_probe_raised_is_judged_as_before(monkeypatch, tmp_path):
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, found_now=[],
                                     description="The list is not sorted by the date a note was written.")
    assert broke == [f"unit: {PINNED}"] and reverted == ["abc"]


def test_a_probe_fix_that_also_broke_a_locked_test_is_reverted(monkeypatch, tmp_path):
    after = _snapshot({PINNED: "failed"}, acceptance="failed")
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, found_now=[], after=after)
    assert "acceptance: [AC-1] creates a note" in broke and reverted == ["abc"]
