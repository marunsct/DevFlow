"""Every operated switch has a review day, and leaves a record in a run whose code asks it while it is on (Fable review
2026-12-10, B9).

Measured over 15 runs: 99 of the 138 switches on left no firing record, so "never acted" and "acted" could not be told
apart; 106 of 127 had no verdict, and nothing said when one was due - a switch was parked, never judged.
"""
from __future__ import annotations

import json

import pytest

from app import switches
from app.observability import switch_firing


def test_every_operated_switch_declares_the_day_it_is_next_judged_by():
    operated = [name for name, declared in switches.DECLARED.items() if declared.place != switches.BUILT]

    undated = [name for name in operated if not switches.DECLARED[name].review_by]

    assert operated and undated == []


def test_a_switch_past_its_review_day_is_named_as_due():
    due = dict(switches.past_its_review("2099-12-31"))

    assert "FIT_CHECK_BLOCKS" in due and "STACK_FACTS" not in due
    assert switches.past_its_review("2000-01-01") == []


def test_a_review_day_that_is_not_a_day_is_refused(tmp_path):
    package = tmp_path / "app"
    package.mkdir()
    (package / "feature.py").write_text(
        'from app.switches import declare_switch\n'
        'declare_switch("A_FEATURE", "Efficiency", review_by="next month")\n', encoding="utf-8")

    with pytest.raises(ValueError, match="not a day"):
        switches.declarations(package)


@pytest.fixture
def a_run(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    (tmp_path / "data" / "transcripts").mkdir(parents=True)
    import app.models.model_pin as pin

    monkeypatch.setattr(pin, "current_run_id", lambda: "run-reached-records")
    return tmp_path / "data" / "transcripts" / "run-reached-records.jsonl"


def _records(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_an_operated_switch_asked_while_on_in_a_run_leaves_one_record(a_run, monkeypatch):
    monkeypatch.setenv("BATCH_ACCEPTANCE_AUTHOR", "on")

    for _ in range(3):
        switches.is_on("BATCH_ACCEPTANCE_AUTHOR", False)

    records = _records(a_run)
    assert switch_firing.reached(records) == ["BATCH_ACCEPTANCE_AUTHOR"]
    assert len(records) == 1


def test_an_operated_switch_asked_while_off_and_a_built_in_fix_leave_none(a_run, monkeypatch):
    monkeypatch.setenv("BATCH_ACCEPTANCE_AUTHOR", "off")

    switches.is_on("BATCH_ACCEPTANCE_AUTHOR", False)
    switches.is_on("STACK_FACTS", False)

    assert switch_firing.reached(_records(a_run)) == []


def test_the_report_tells_a_switch_reached_from_one_never_asked():
    on = {"kind": "provenance", "switches_on": ["BATCH_ACCEPTANCE_AUTHOR", "OBSERVATION_FOLDING"]}
    asked = {"kind": "switch_reached", "switch": "BATCH_ACCEPTANCE_AUTHOR", "message": "x"}

    line = switch_firing.no_signal_line([on, asked])

    assert "reached while on 1 (BATCH_ACCEPTANCE_AUTHOR)" in line and "never asked 1 (OBSERVATION_FOLDING)" in line


def test_the_register_names_the_switches_past_their_review_day():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "switch_register", Path(__file__).resolve().parents[1] / "scripts" / "loop" / "switch_register.py")
    register = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(register)

    block = "\n".join(register.render({}, [], today="2099-12-31"))

    assert "Past their review day (2099-12-31):" in block and "`FIT_CHECK_BLOCKS`" in block
    assert "No switch is past its review day" in "\n".join(register.render({}, [], today="2000-01-01"))
