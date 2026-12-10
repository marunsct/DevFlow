"""A run's ledger row carries its model minutes as first pass and second pass, its reasoning minutes, and the fixing
visits' minutes by the source of their defect and by how it ended.

Measured over fifteen runs (Fable deep review 2026-12-10, waste angle 3.3 and 4.3): about half of all model time was
a second pass (a specification revised after its review, a suite sent back, fixes, re-plans), half of the fixes'
minutes ended with nothing measured as fixed, and half of every model second was reasoning. None of it was in the
ledger, so no change to any of them could be seen from one run to the next.
"""
from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "scripts" / "loop"


def _module(name: str):
    spec = importlib.util.spec_from_file_location(f"loop_{name}_pass_minutes", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _at(minute: float) -> str:
    seconds = int(minute * 60)
    return f"2026-12-10T{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}+00:00"


def _call(stage: str, start: float, end: float, *, output: int = 100, reasoning_chars: int = 0) -> list[dict]:
    return [{"at": _at(start), "stage": stage, "kind": "model_request"},
            {"at": _at(end), "stage": stage, "kind": "model_response", "usage": {"output_tokens": output},
             "reasoning_chars": reasoning_chars}]


def _defect(stage: str, minute: float, event: str, source: str, sprint: int = 1) -> dict:
    return {"at": _at(minute), "stage": stage, "kind": "defect", "event": event, "source": source, "round": 1,
            "index": 0, "sprint": sprint}


def _row(records: list[dict]) -> dict:
    return _module("kpi").kpis(sorted(records, key=lambda r: r["at"]))


def test_a_draft_sent_back_after_its_review_is_a_second_pass():
    records = [*_call("acceptance_author_0", 0, 10), *_call("acceptance_review_1", 10, 12),
               *_call("acceptance_author_1", 12, 16), *_call("acceptance_review_2", 16, 17)]

    row = _row(records)

    assert (row["first_pass_minutes"], row["second_pass_minutes"]) == (12.0, 5.0)


def test_two_stages_asking_side_by_side_are_one_visit_each():
    records = [*_call("consult_backend", 0, 3), *_call("consult_database", 1, 4),
               *_call("consult_backend", 3, 6), *_call("consult_database", 4, 7)]

    row = _row(records)

    assert (row["first_pass_minutes"], row["second_pass_minutes"]) == (12.0, 0.0)


def test_fixing_and_a_lead_s_plan_after_it_are_second_passes_and_a_new_sprint_starts_a_first_pass():
    records = [*_call("drafting", 0, 5), _defect("test_round_1", 5, "raised", "test round"),
               *_call("defect_fix_1_0", 6, 8), *_call("technical_lead", 8, 11),
               _defect("test_round_1", 11, "raised", "test round", sprint=2), *_call("drafting", 12, 16)]

    row = _row(records)

    assert (row["first_pass_minutes"], row["second_pass_minutes"]) == (9.0, 5.0)


def test_the_fixing_visits_minutes_are_split_by_their_defect_s_source_and_outcome():
    records = [_defect("test_round_1", 0, "raised", "test round"),
               *_call("defect_fix_1_0", 0, 4), _defect("defect_fix_1_0", 4, "fixed", "mutation"),
               *_call("defect_fix_1_1", 5, 8), _defect("defect_fix_1_1", 8, "left open", "acceptance suite"),
               *_call("defect_fix_1_2", 9, 10), _defect("defect_fix_1_2", 10, "left open", "mutation")]

    row = _row(records)

    assert {k: v for k, v in row.items() if k.startswith("fix_minutes_")} == {
        "fix_minutes_source_mutation": 5.0, "fix_minutes_source_acceptance_suite": 3.0,
        "fix_minutes_outcome_fixed": 4.0, "fix_minutes_outcome_left_open": 4.0}


def test_reasoning_minutes_are_each_call_s_seconds_by_its_share_of_reasoning():
    records = [*_call("principal_architect", 0, 10, output=1000, reasoning_chars=3000),
               *_call("drafting", 10, 14, output=1000, reasoning_chars=0)]

    row = _row(records)

    assert row["reasoning_minutes_estimated"] == 7.5


def test_the_new_minutes_are_columns_of_the_ledger(tmp_path):
    ledger = tmp_path / "ledger.csv"
    row = {"run": "r1", **_row([_defect("test_round_1", 0, "raised", "test round"), *_call("defect_fix_1_0", 0, 4),
                                _defect("defect_fix_1_0", 4, "fixed", "mutation")])}

    _module("kpi_ledger").append(ledger, row)

    with ledger.open(newline="") as handle:
        written = next(csv.DictReader(handle))
    assert {k: written[k] for k in ("second_pass_minutes", "fix_minutes_source_mutation",
                                    "fix_minutes_outcome_fixed")} == {
        "second_pass_minutes": "4.0", "fix_minutes_source_mutation": "4.0", "fix_minutes_outcome_fixed": "4.0"}
