"""A feature line the brief's interface section states again is one criterion, not two (FEWER_OVERLAPPING_CRITERIA).

Measured on a library brief: two behaviours were each numbered twice - once as a feature, once as the interface line
saying the same thing - tested in two files each, and a repair fixed one copy of a mistyped expected value and left the
other, so a delivered behaviour read as not delivered. With the switch on, the interface line is kept and records the
feature line as covered by it; a feature no interface line states stays a criterion of its own. Off, nothing changes.
"""
from __future__ import annotations

import pytest

from app.acceptance import suite
from app.acceptance.criteria import Criterion, number

BRIEF = """# Product Brief: Ledger

## Requirements
1. **Features**:
   - Create an entry with a name and an amount
   - Delete an entry
   - Count the entries in a category
   - Entries survive a restart of the service

## Interface
- `POST /entries` with `{"name": ..., "amount": ...}` creates an entry and answers 201 with it.
- A name that is missing is refused with 400, and nothing is stored.
- `DELETE /entries/{id}` answers 204, or 404.
- `GET /summary` lists each entry's name with its count.

## Acceptance Criteria
- Entries persist across restarts
"""

LIBRARY = """# Product Brief: Figures

## Requirements
1. **Features**:
   - Work out the average of some numbers
   - Show a number with thousands separators

## Interface
- `figures.average(numbers)` returns the arithmetic mean of a list of numbers.
- `figures.grouped(number)` returns the number written with a comma between each group of three digits.
"""


@pytest.fixture
def on(monkeypatch):
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.setenv("FEWER_OVERLAPPING_CRITERIA", "on")


@pytest.fixture
def off(monkeypatch):
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.delenv("FEWER_OVERLAPPING_CRITERIA", raising=False)


def test_off_every_feature_and_interface_line_is_numbered_as_before(off):
    assert [c.text for c in number(BRIEF)] == [
        "Create an entry with a name and an amount",
        "Delete an entry",
        "Count the entries in a category",
        "Entries survive a restart of the service",
        'POST /entries with {"name": ..., "amount": ...} creates an entry and answers 201 with it',
        "A name that is missing is refused with 400, and nothing is stored",
        "DELETE /entries/{id} answers 204, or 404",
        "GET /summary lists each entry's name with its count",
        "Entries persist across restarts",
    ]
    assert all(not c.covers for c in number(BRIEF))


def test_on_an_interface_line_stating_a_feature_carries_it_and_the_rest_stay(on):
    criteria = number(BRIEF)

    assert [(c.id, c.text, c.covers) for c in criteria] == [
        ("AC-1", "Count the entries in a category", ()),
        ("AC-2", "Entries survive a restart of the service", ()),
        ("AC-3", 'POST /entries with {"name": ..., "amount": ...} creates an entry and answers 201 with it',
         ("Create an entry with a name and an amount",)),
        ("AC-4", "A name that is missing is refused with 400, and nothing is stored", ()),
        ("AC-5", "DELETE /entries/{id} answers 204, or 404", ("Delete an entry",)),
        ("AC-6", "GET /summary lists each entry's name with its count", ()),
        ("AC-7", "Entries persist across restarts", ()),
    ]


def test_on_a_function_the_interface_names_carries_the_feature_its_name_says(on):
    criteria = number(LIBRARY)

    assert [(c.text[:18], c.covers) for c in criteria] == [
        ("Show a number with", ()),
        ("figures.average(nu", ("Work out the average of some numbers",)),
        ("figures.grouped(nu", ()),
    ]


def test_on_the_carried_feature_is_named_in_the_criteria_every_stage_reads(on, tmp_path):
    criteria = number(BRIEF)

    suite.save_criteria(tmp_path, criteria)

    written = (tmp_path / "docs" / "acceptance_criteria.md").read_text()
    assert '**AC-5** DELETE /entries/{id} answers 204, or 404 (also carries the brief\'s feature: "Delete an entry")' in written
    assert [c.covers for c in suite.criteria(tmp_path)] == [c.covers for c in criteria]


def test_a_criterion_saved_before_this_reads_back_unchanged(tmp_path):
    suite.save_criteria(tmp_path, [Criterion("AC-1", "Delete an entry", "brief")])

    assert suite.criteria(tmp_path) == [Criterion("AC-1", "Delete an entry", "brief")]
    assert "carries" not in (tmp_path / "docs" / "acceptance_criteria.md").read_text()
