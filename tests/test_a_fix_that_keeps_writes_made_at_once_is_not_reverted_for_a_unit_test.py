"""A fix after which writes made at the same moment are each kept stays over a unit test it broke, which is raised.

Measured on one run: the service's store lost creates sent at once; three fixes opened its connection for use on any
thread, the harness's probe then kept all 16 creates, and each fix was reverted for one unit test that asserted the
old connect call's exact arguments. The product shipped losing writes. The unit test is raised for the next round to
bring up to date, as for a locked test a fix made pass.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app import ci
from app.acceptance import concurrent_write_probe as probe
from app.graph import engineering

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PINNED = "tests/test_main.py › test_get_db_opens_the_database"
FINDING = (SimpleNamespace(method="POST", path="/notes"), {"statuses": [500] * 16, "sent": 16})


def _snapshot(unit, **more):
    return ci.Snapshot(label="s", unit=unit, unit_ran=True, acceptance={"[AC-1] creates": "passed"},
                       acceptance_ran=True, **more)


BEFORE = _snapshot({PINNED: "passed", "tests/test_main.py › test_lists": "passed"})
AFTER = _snapshot({PINNED: "failed", "tests/test_main.py › test_lists": "passed"})


def _after_the_fix(monkeypatch, root, *, lost_before, found_now, after=AFTER):
    """The fix measured: the probe's ask before it is `lost_before`; asked again, the sandbox's probe finds `found_now`."""
    probe.remember_the_ask(root, lost_before)
    monkeypatch.setattr(probe, "concurrent_write_errors", lambda _root, runner=None: found_now)
    monkeypatch.setattr(engineering, "ci_applies", lambda _: True)
    monkeypatch.setattr(ci, "load", lambda _root, _which: BEFORE)
    monkeypatch.setattr(ci, "take", lambda _root, _label: after)
    monkeypatch.setattr(ci, "save", lambda _root, _snap, **_kw: None)
    monkeypatch.setattr(ci, "commit", lambda _root, _message: "c0ffee")
    reverted = []
    monkeypatch.setattr(ci, "revert_to", lambda _root, base: reverted.append(base) or True)
    broke = engineering.after_a_fix(str(root), "abc", "defect_fix_2_0", "Writes made at the same moment ...")
    return broke, reverted


def test_the_fix_stays_when_writes_made_at_once_are_kept_now(monkeypatch, tmp_path):
    assert _after_the_fix(monkeypatch, tmp_path, lost_before=True, found_now=[]) == ([], [])


def test_the_unit_test_it_broke_is_raised_saying_the_fix_kept_writes_made_at_once(monkeypatch, tmp_path):
    from app.graph import workflow

    _after_the_fix(monkeypatch, tmp_path, lost_before=True, found_now=[])
    [defect] = workflow._the_unit_tests_a_kept_fix_broke(
        {"repository": SimpleNamespace(root_path=str(tmp_path))})["review_defects"]

    assert defect.description.startswith(f"Regression: `unit: {PINNED}` passed before")
    assert "same moment" in defect.actual_behavior and "out of date" in defect.actual_behavior
    assert "locked acceptance test" not in defect.actual_behavior
    text = " ".join([defect.description, defect.actual_behavior, defect.expected_behavior])
    assert not BANNED.search(text)


def test_a_fix_after_which_writes_are_still_lost_is_reverted(monkeypatch, tmp_path):
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, lost_before=True, found_now=[FINDING])
    assert broke == [f"unit: {PINNED}"] and reverted == ["abc"]


def test_a_fix_where_no_writes_were_lost_before_is_judged_as_before(monkeypatch, tmp_path):
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, lost_before=False, found_now=[])
    assert broke == [f"unit: {PINNED}"] and reverted == ["abc"]


def test_a_fix_that_also_broke_a_locked_test_is_reverted(monkeypatch, tmp_path):
    after = ci.Snapshot(label="s", unit={PINNED: "failed"}, unit_ran=True,
                        acceptance={"[AC-1] creates": "failed"}, acceptance_ran=True)
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, lost_before=True, found_now=[], after=after)
    assert "acceptance: [AC-1] creates" in broke and reverted == ["abc"]


def test_a_probe_that_cannot_run_keeps_nothing(monkeypatch, tmp_path):
    broke, reverted = _after_the_fix(monkeypatch, tmp_path, lost_before=True, found_now=None)
    assert broke == [f"unit: {PINNED}"] and reverted == ["abc"]
