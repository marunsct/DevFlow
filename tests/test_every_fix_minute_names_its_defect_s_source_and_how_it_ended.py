"""Every fixing minute in the ledger names its defect's source and how the defect ended (combined plan 2026-12-22,
item 1).

Measured over the last 300 ledger rows: of about 5,000 fixing minutes, 2,958 had no outcome and 1,502 no source. The
rewrite path answers each defect under one stage name for the whole batch (`defect_fix`), with the defect's id on the
record that shows it, while its outcome is written later under the defect's own stage (`defect_fix_<round>_<index>`).
The ledger split minutes by visit, so a batch's minutes took the first defect's source and no outcome at all. Each
call is now put to the defect it was shown, and that defect's next outcome.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "scripts" / "loop"


def _kpi():
    spec = importlib.util.spec_from_file_location("loop_kpi_fix_minutes", ROOT / "kpi.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _at(minute: float) -> str:
    seconds = int(minute * 60)
    return f"2026-12-21T{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}+00:00"


def _defect(stage: str, minute: float, event: str, defect_id: str, source: str) -> dict:
    return {"at": _at(minute), "stage": stage, "kind": "defect", "event": event, "defect_id": defect_id,
            "source": source, "sprint": None, "round": None, "index": None}


def _call(stage: str, start: float, end: float) -> list[dict]:
    return [{"at": _at(start), "stage": stage, "kind": "model_request"},
            {"at": _at(end), "stage": stage, "kind": "model_response", "usage": {"output_tokens": 100}}]


def _fix_minutes(records: list[dict]) -> dict:
    row = _kpi().kpis(sorted(records, key=lambda r: r["at"]))
    return {k: v for k, v in row.items() if k.startswith("fix_minutes_")}


def test_a_batch_rewrite_s_minutes_go_to_each_defect_s_own_source_and_outcome():
    records = [
        {"at": _at(0), "stage": "test_round_1", "kind": "defect", "event": "raised", "defect_id": "aaa",
         "source": "acceptance suite", "sprint": 0},
        _defect("defect_fix", 1, "shown", "aaa", "acceptance suite"), *_call("defect_fix", 1, 5),
        _defect("defect_fix", 5, "rewrite reply", "aaa", "acceptance suite"),
        _defect("defect_fix", 6, "shown", "bbb", "page check"), *_call("defect_fix", 6, 8),
        _defect("defect_fix", 8, "rewrite reply", "bbb", "page check"),
        _defect("defect_fix_1_4", 9, "reverted", "aaa", "acceptance suite"),
        _defect("defect_fix_1_2", 9.5, "fixed", "bbb", "page check"),
    ]

    minutes = _fix_minutes(records)

    assert minutes == {"fix_minutes_source_acceptance_suite": 4.0, "fix_minutes_source_page_check": 2.0,
                       "fix_minutes_outcome_reverted": 4.0, "fix_minutes_outcome_fixed": 2.0}


def test_a_defect_shown_again_takes_the_outcome_that_followed_that_call():
    records = [
        _defect("defect_fix", 0, "shown", "aaa", "test round"), *_call("defect_fix", 0, 3),
        _defect("defect_fix_1_0", 3.5, "left open", "aaa", "test round"),
        {"at": _at(4), "stage": "test_round_2", "kind": "defect", "event": "raised", "defect_id": "aaa",
         "source": "test round", "sprint": 0},
        _defect("defect_fix", 5, "shown", "aaa", "test round"), *_call("defect_fix", 5, 6),
        _defect("defect_fix_2_0", 6.5, "fixed", "aaa", "test round"),
    ]

    minutes = _fix_minutes(records)

    assert (minutes["fix_minutes_outcome_left_open"], minutes["fix_minutes_outcome_fixed"]) == (3.0, 1.0)
