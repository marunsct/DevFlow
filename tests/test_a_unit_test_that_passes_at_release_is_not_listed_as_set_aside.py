"""A unit test set aside early in the run that passes in the last unit run is not listed as set aside at release.

Measured on three delivered products: one, two and nine unit tests set aside in an early sprint were fixed later, ran
and passed in the last unit run (49 of 49 on one), and the release still told its reader they were set aside.
"""
from __future__ import annotations

import json
import subprocess

import pytest

from app import ci
from app.graph import unit_test_quarantine

ADDS, EDITS, SKIPS = (f"tests/notes.test.js › {name}" for name in ("adds a note", "edits a note", "skips a blank"))


def _a_repository(root):
    """Every run's workspace is one; without it nothing can say the product is unchanged."""
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty",
                    "-m", "first"], cwd=root, check=True)


@pytest.fixture
def product(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "on")
    _a_repository(tmp_path)
    for state in ("first", "second"):
        unit_test_quarantine.after_a_green_measurement(
            tmp_path, {ADDS: "failed", EDITS: "failed", SKIPS: "failed", "other": "passed"}, state)
    return tmp_path


def _measured(root, **outcomes):
    ci.keep_the_unit_run(root, [], False, "", outcomes["unit"], True)


def test_one_that_runs_and_passes_is_withdrawn_and_one_that_fails_is_still_named(product):
    _measured(product, unit={ADDS: "passed", EDITS: "failed", SKIPS: "skipped"})
    assert unit_test_quarantine.withdraw_what_passes(product) == [ADDS]
    (note,) = unit_test_quarantine.release_note(product)
    assert note.startswith(f"2 {unit_test_quarantine.SET_ASIDE}")
    assert "edits a note" in note and "skips a blank" in note and "adds a note" not in note


def test_one_that_did_not_run_is_still_named(product):
    _measured(product, unit={"other": "passed"})
    assert unit_test_quarantine.withdraw_what_passes(product) == []
    assert len(unit_test_quarantine.set_aside(product)) == 3


def test_one_withdrawn_is_counted_from_nothing_when_it_fails_again(product):
    _measured(product, unit={ADDS: "passed"})
    unit_test_quarantine.withdraw_what_passes(product)
    still = unit_test_quarantine.after_a_green_measurement(product, {ADDS: "failed", "other": "passed"}, "third")
    assert still == [ADDS]
    assert ADDS not in json.loads((product / unit_test_quarantine.STORE).read_text())["set_aside"]
