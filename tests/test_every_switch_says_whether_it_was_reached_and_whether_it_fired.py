"""Every switch says whether a run's code reached it and whether it acted (combined plan 2026-12-22, item 7).

Measured: of 142 switch names recorded "on" in the last 300 runs, 89 were on in at least 100 runs with no firing
record in any of them, and the register printed "no signal" for 47 switches: "never acted" and "acted and changed
nothing" could not be told apart. A switch with no text of its own in a request now says where it acts, once a run
(`switch_fired`); the register prints, per switch, the runs that reached it and the runs it fired in, as numbers, from
the same records a run's KPI row is written from.
"""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import pytest

from app import switches
from app.observability import switch_firing

ROOT = Path(__file__).resolve().parents[1]


def _register():
    spec = importlib.util.spec_from_file_location("switch_register_reached_fired",
                                                  ROOT / "scripts" / "loop" / "switch_register.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def a_run(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    (tmp_path / "data" / "transcripts").mkdir(parents=True)
    import app.models.model_pin as pin

    run = f"run-{tmp_path.name}"  # a run of its own: a switch says it fired once a run and process
    monkeypatch.setattr(pin, "current_run_id", lambda: run)
    return tmp_path / "data" / "transcripts" / f"{run}.jsonl"


def _records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_a_switch_that_acts_says_so_once_a_run(a_run):
    for _ in range(3):
        switches.switch_fired("REVIEWS_WITHOUT_REASONING", "the review asked without reasoning")

    records = _records(a_run)

    assert len(records) == 1
    assert switch_firing.fired(records) == ["REVIEWS_WITHOUT_REASONING"]


def test_the_review_model_asked_while_the_switch_is_on_records_that_it_fired(a_run, monkeypatch):
    from app.agents import reviews_without_reasoning

    monkeypatch.setenv("REVIEWS_WITHOUT_REASONING", "on")
    monkeypatch.setattr("app.agents.thinking.without_reasoning", lambda model: model)

    reviews_without_reasoning.the_review_model(object())

    assert "REVIEWS_WITHOUT_REASONING" in switch_firing.fired(_records(a_run))


def test_a_switch_that_says_where_it_acts_has_a_firing_signature():
    assert "REVIEWS_WITHOUT_REASONING" in switch_firing.firing_signatures()
    assert "UNIT_TEST_QUARANTINE" not in switch_firing.firing_signatures()


def _ledger_row(run: str, records: list[dict]) -> dict:
    """The KPI row's switch columns, as `scripts/loop/kpi.py` writes them from a transcript."""
    on = switch_firing.on_throughout(records)
    return {"run": run, "benchmark": "notes-api", "switches_on": " ".join(on),
            "switches_fired": " ".join(switch_firing.fired(records)) or "none",
            "switches_reached": " ".join(switch_firing.reached(records)) or "none", "active_minutes": "30"}


def test_the_register_prints_runs_reached_and_runs_fired_as_numbers(tmp_path):
    on = ["OBSERVATION_FOLDING", "REVIEWS_WITHOUT_REASONING", "UNIT_TEST_QUARANTINE"]
    acted = [
        {"kind": "provenance", "switches_on": on},
        {"kind": "switch_reached", "switch": "REVIEWS_WITHOUT_REASONING", "message": "x"},
        {"kind": "switch_fired", "switch": "REVIEWS_WITHOUT_REASONING", "message": "REVIEWS_WITHOUT_REASONING acted"},
        {"kind": "switch_reached", "switch": "OBSERVATION_FOLDING", "message": "x"},
        {"kind": "model_request", "messages": [{"content": "[Folded by the harness to keep this conversation small]"}]},
        {"kind": "switch_reached", "switch": "UNIT_TEST_QUARANTINE", "message": "x"},
    ]
    idle = [{"kind": "provenance", "switches_on": on}]
    ledger = tmp_path / "ledger.csv"
    rows = [_ledger_row("run-acted", acted), _ledger_row("run-idle", idle)]
    with ledger.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    bench = tmp_path / "bench"
    bench.mkdir()
    for run in ("run-acted", "run-idle"):
        (bench / f"{run}.json").write_text('{"score": 1.0}')
    register = _register()

    lines = register.rows({name: ("Efficiency", True) for name in on},
                          register._runs(ledger, bench, families={"notes-api"}))

    cells = {line.split("|")[1].strip(" `"): [c.strip() for c in line.strip("|").split("|")] for line in lines}
    assert cells["REVIEWS_WITHOUT_REASONING"][3:6] == ["2", "1 of 2", "1"]
    assert cells["OBSERVATION_FOLDING"][3:6] == ["2", "1 of 2", "1"]
    assert cells["UNIT_TEST_QUARANTINE"][3:6] == ["2", "1 of 2", "no signature"]


def test_a_rule_that_could_not_apply_is_a_counted_event_of_the_run():
    kpi = importlib.util.spec_from_file_location("loop_kpi_rules", ROOT / "scripts" / "loop" / "kpi.py")
    module = importlib.util.module_from_spec(kpi)
    kpi.loader.exec_module(module)
    records = [{"kind": "rule_could_not_apply", "check": "runner_totals", "why": "a summary of no known runner"},
               {"kind": "rule_could_not_apply", "check": "runner_totals", "why": "another summary"},
               {"kind": "rule_could_not_apply", "check": "contract_ids", "why": "an id in no criterion"}]

    numbers = module.with_rules_that_could_not_apply({}, records)

    assert numbers == {"rules_could_not_apply": 3, "rules_could_not_apply_runner_totals": 2,
                       "rules_could_not_apply_contract_ids": 1}


def test_listing_the_switches_on_for_a_run_s_provenance_reaches_none_of_them(a_run, monkeypatch):
    """Measured on the ledger: 404 of 413 runs that kept the record had every switch on "reached", because the
    provenance segment asks each switch whether it is on inside the run. A listing is not the code asking."""
    from app.observability import provenance

    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")

    assert "UNIT_TEST_QUARANTINE" in provenance.switches_on()
    assert switch_firing.reached(_records(a_run)) == []


def test_after_a_listing_the_code_asking_the_switch_still_reaches_it(a_run, monkeypatch):
    from app.observability import provenance

    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    provenance.switches_on()

    switches.is_on("UNIT_TEST_QUARANTINE", False)

    assert switch_firing.reached(_records(a_run)) == ["UNIT_TEST_QUARANTINE"]
