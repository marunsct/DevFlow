"""A lossy numeric bound the specification invents, and the brief never states, is sent back at the design review
(LF.2253, behind `SPEC_BOUNDS_NOT_IN_THE_BRIEF`).

Measured on two runs that lost a stated need while every locked test passed:
- `tests/captured/a-specification-rounding-a-json-number-the-brief-states-no-precision-for.json`: the brief wants "the
  same numbers as JSON for my spreadsheet scripts" and states no precision; the specification rounded the JSON hours to
  one decimal place, 1.75 hours came out as 1.8, and 3 of 9 hidden tests reading the JSON hours failed.
- `tests/captured/a-specification-cutting-a-search-at-a-day-count-the-brief-never-gives.json`: the brief allows no
  next opening only for a renovated shop; the specification walked at most 8 calendar days, holiday days counted, so an
  ordinary shop whose next opening day was a holiday answered None.
Both specifications passed the design review. Replayed on 782 stored specifications of 16 families: 14 are named,
each a rounding of a value a program reads or a search window the brief never gives.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.agents.principal_architect import TechnicalSpecificationOutput
from app.graph import workflow
from app.graph.bounds_not_in_the_brief import bounds_only_the_specification_sets
from workflow_nodes import a_specification, an_architecture_review

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CAPTURED = Path(__file__).parent / "captured"
ROUNDED = json.loads((CAPTURED / "a-specification-rounding-a-json-number-the-brief-states-no-precision-for.json")
                     .read_text())
WINDOWED = json.loads((CAPTURED / "a-specification-cutting-a-search-at-a-day-count-the-brief-never-gives.json")
                      .read_text())
_LISTS = {name for name, field in TechnicalSpecificationOutput.model_fields.items() if field.annotation == list[str]}


def _specification(captured):
    return a_specification(**{name: lines for name, lines in captured["specification"].items() if name in _LISTS})


def _state(captured, **more):
    return {"technical_specification": _specification(captured), "document": SimpleNamespace(text=captured["brief"]),
            **more}


def _reviewed(tmp_path, captured):
    update, _ = an_architecture_review(
        tmp_path, workflow.ArchitectureReviewOutput(status="approved", findings=[]), state=_state(captured),
        patches={"app.graph.workflow._a_bound_the_brief_never_states": workflow._a_bound_the_brief_never_states})
    return update


@pytest.mark.parametrize("captured, named", [
    (ROUNDED, "1 decimal place"),
    (WINDOWED, "search window (8)"),
], ids=["json-rounded-to-one-decimal", "search-cut-at-eight-days"])
def test_the_design_review_sends_back_a_bound_the_brief_never_states(tmp_path, monkeypatch, captured, named):
    monkeypatch.setenv("SPEC_BOUNDS_NOT_IN_THE_BRIEF", "on")

    update = _reviewed(tmp_path, captured)

    finding = update["architecture_review"].findings[-1]
    assert update["stage"] == "principal_architect" and update["specification_bounds_checked"] is True
    assert finding.severity == "major" and named in finding.description
    assert "assumption the owner must see" in finding.required_remediation
    assert not BANNED.search(finding.description + finding.required_remediation + finding.evidence)


def test_with_the_switch_off_the_review_stands(tmp_path, monkeypatch):
    monkeypatch.setenv("SPEC_BOUNDS_NOT_IN_THE_BRIEF", "off")

    update = _reviewed(tmp_path, ROUNDED)

    assert update["architecture_review"].findings == [] and update["stage"] != "principal_architect"


def test_it_is_not_raised_twice_nor_on_the_last_revision(monkeypatch):
    monkeypatch.setenv("SPEC_BOUNDS_NOT_IN_THE_BRIEF", "on")
    spent = workflow.MAX_ARCHITECTURE_REVISIONS - 1

    assert workflow._a_bound_the_brief_never_states(_state(ROUNDED, specification_bounds_checked=True), "") is None
    assert workflow._a_bound_the_brief_never_states(_state(ROUNDED, architecture_revision_count=spent), "") is None


@pytest.mark.parametrize("added", [
    "Show each client's hours to two decimals.",
    "Round the hours to one decimal place.",
], ids=["two-decimals", "one-decimal-place"])
def test_a_precision_the_brief_states_is_never_named(added):
    statement = "- The JSON report carries each client's hours rounded to two decimal places."

    assert bounds_only_the_specification_sets({"data_contracts": [statement]}, ROUNDED["brief"]) != []
    assert bounds_only_the_specification_sets({"data_contracts": [statement]}, ROUNDED["brief"] + "\n" + added) == []


def test_a_cut_of_output_a_program_reads_is_named_unless_the_brief_gives_it():
    statement = "- The JSON report lists at most 20 entries; the rest are dropped."

    assert [(b.kind, b.number) for b in bounds_only_the_specification_sets(
        {"data_contracts": [statement]}, ROUNDED["brief"])] == [("cut", 20)]
    assert bounds_only_the_specification_sets(
        {"data_contracts": [statement]}, ROUNDED["brief"] + "\nOnly my 20 biggest clients matter.") == []


def test_a_window_the_brief_states_is_never_named():
    statement = "- `next_opening` searches within 7 days and returns None when no opening falls inside them."
    brief = WINDOWED["brief"] + "\nIt is enough to look within 7 days of the question."

    assert bounds_only_the_specification_sets({"function_contracts": [statement]}, WINDOWED["brief"]) != []
    assert bounds_only_the_specification_sets({"function_contracts": [statement]}, brief) == []


@pytest.mark.parametrize("statement", [
    # A person's view, with the program's output kept whole (stored specifications of other runs).
    "- Rounding/formatting rules beyond the two the brief implies: the readable average is rounded to 2 decimal places "
    "for display; JSON carries the exact value.",
    "- Human size format stated once here, and it lives in one function (`format_size` in `dupes/dupes/formatting.py`): "
    "`f\"{size_bytes} bytes\"` below 1024, otherwise `f\"{size_bytes / 1024:.1f} KB\"`, `f\"{size_bytes / 1024 ** 2:.1f} "
    "MB\"`, `f\"{size_bytes / 1024 ** 3:.1f} GB\"`, with 1 KB = 1024 bytes. This one format is used identically in every "
    "human-readable line; the JSON never uses it and always carries exact integer bytes.",
    # A rounding a check applies to compare, not one an output is given in.
    "- test_acceptance_json_matches_human_values: every JSON `min`/`max`/`total` equals the readable line (average "
    "compared after rounding to 2 decimals).",
    # A retry bound with no answer of none, and a bound the sentence denies.
    "- If payload.code is None (generate): the route loops up to 10 attempts, each generating a code and attempting the "
    "same INSERT; on IntegrityError it retries with a fresh code.",
    "- The JSON hours are never rounded to one decimal place; they carry the full value.",
], ids=["display-with-exact-json", "human-size-format", "compared-after-rounding", "code-retry-loop", "denied"])
def test_what_loses_nothing_a_program_reads_is_never_named(statement):
    assert bounds_only_the_specification_sets({"data_contracts": [statement]}, ROUNDED["brief"]) == []


def test_records_of_rejected_alternatives_are_not_statements():
    decided = {"decisions": ["Alternatives: round the JSON hours to two decimal places instead of one."]}

    assert bounds_only_the_specification_sets(decided, ROUNDED["brief"]) == []
