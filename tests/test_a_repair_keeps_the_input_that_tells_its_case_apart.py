"""A repair of a locked test may correct what it expects, not trade the input that told its case apart for one other
tests already give (LF.2431).

Measured on a CLI splitting bills: the dispute ruled a locked test of an amount that does not divide evenly wrong on
its expected shares, and the repair replaced the uneven amount with an even one another test already used. The test
kept its name, passed at once, and nothing in the suite told apart a product that loses the odd cent.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from app.acceptance import junit, suite, suite_repair
from app.acceptance import suite_against_itself as itself
from app.graph import acceptance_nodes
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
TITLE = "test_ac3_an_uneven_amount_leaves_its_cent_to_the_first"
EVEN = "test_ac1_an_amount_is_split_evenly"
LOCKED = f'''def {TITLE}(run_cli):
    finished = run_cli("split", "100.00", "--people", "3")
    assert finished.stdout.split() == ["33.33", "33.33", "33.33"]


'''
OTHER = f'''def {EVEN}(run_cli):
    finished = run_cli("split", "90.00", "--people", "3")
    assert finished.stdout.split() == ["30.00", "30.00", "30.00"]
'''
#: The repair the run locked: the even amount of the other test, and its shares.
TRADED = LOCKED.replace('"100.00"', '"90.00"').replace('"33.33", "33.33", "33.33"', '"30.00", "30.00", "30.00"')
#: A repair that corrects the expected shares of the same amount.
CORRECTED = LOCKED.replace('"33.33", "33.33", "33.33"', '"33.34", "33.33", "33.33"')
#: A repair that moves to another uneven amount of its own.
ITS_OWN = LOCKED.replace('"100.00"', '"10.00"').replace('"33.33", "33.33", "33.33"', '"3.34", "3.33", "3.33"')
BRIEF = "# Brief\n## Features\n- Split a bill between people; a cent left over goes to the first person\n"


def _under_repair(tmp_path, *, on=suite_repair.ON_A_JUDGEMENT):
    contract.write(tmp_path, pack_named("python-cli"), "bills", "Bills")
    folder = tmp_path / "bills" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    spec = folder / "test_split.py"
    spec.write_text(LOCKED + OTHER)
    suite.save_criteria(tmp_path, [SimpleNamespace(id="AC-1", text="Split evenly", source="brief"),
                                   SimpleNamespace(id="AC-3", text="A cent left over", source="brief")])
    suite.lock(tmp_path)
    suite.unlock(tmp_path)
    suite.repairing(tmp_path, [TITLE], on=on)
    return spec


def _the_other_passed(root):
    (root / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": 1, "failed": 1, "criteria": {
        "AC-1": {"status": "passing", "tests": [{"name": EVEN, "outcome": "passed"}]},
        "AC-3": {"status": "failing", "tests": [{"name": TITLE, "outcome": "failed"}]}}}))


def test_a_repair_that_trades_its_own_input_for_one_the_product_passed_is_named(tmp_path):
    spec = _under_repair(tmp_path)
    _the_other_passed(tmp_path)
    spec.write_text(TRADED + OTHER)

    [finding] = itself.repairs_that_dropped_their_distinguishing_input(tmp_path)

    assert TITLE in finding and "'100.00'" in finding
    assert f"`{EVEN}`, which the product already passed" in finding
    assert not BANNED.search(finding)


@pytest.mark.parametrize("repaired", [CORRECTED, ITS_OWN], ids=["expectation-corrected", "a-case-of-its-own"])
def test_a_repair_that_keeps_a_case_of_its_own_is_not_named(tmp_path, repaired):
    spec = _under_repair(tmp_path)
    spec.write_text(repaired + OTHER)

    assert itself.repairs_that_dropped_their_distinguishing_input(tmp_path) == []


def test_a_test_whose_fault_the_harness_showed_may_change_its_input(tmp_path):
    spec = _under_repair(tmp_path, on=suite_repair.ON_THE_CHECKS)
    spec.write_text(TRADED + OTHER)

    assert itself.repairs_that_dropped_their_distinguishing_input(tmp_path) == []


def _reviewed(monkeypatch, tmp_path, spec, *, rounds):
    measured: list[str] = []

    def the_suite_in_the_sandbox(root, **kwargs):
        measured.append(spec.read_text())
        return suite.AcceptanceResult(ran=True, exit_code=0, command="pytest", report=junit.Report(
            found=True, tests=[junit.TestResult(name=TITLE, outcome="passed"),
                               junit.TestResult(name=EVEN, outcome="passed")]))

    monkeypatch.setenv("TARGETED_SUITE_REPAIR", "on")
    monkeypatch.setattr(suite, "run", the_suite_in_the_sandbox)
    monkeypatch.setattr("app.acceptance.spec_dry_run.findings", lambda root: [])  # the dry run is a process
    monkeypatch.setattr("app.agents.acceptance_reviewer.create_acceptance_reviewer_agent", lambda *a, **k: object())
    monkeypatch.setattr("app.graph.workflow._run_gated_agent", lambda state, config, *, output_key, next_stage, **k: {
        output_key: SimpleNamespace(approved=True, findings=[]), "stage": next_stage})
    update = acceptance_nodes.acceptance_review(
        {"repository": SimpleNamespace(root_path=str(tmp_path)), "acceptance_round": rounds,
         "document": SimpleNamespace(text=BRIEF)},
        {"configurable": {"thread_id": "t"}},
        acceptance_nodes.Context(model=None, judgement_model=None, checkpointer=None, repo_root=None))
    return update, measured


def test_the_review_sends_the_repair_back_to_its_writers_and_does_not_lock(monkeypatch, tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(TRADED + OTHER)

    update, _ = _reviewed(monkeypatch, tmp_path, spec, rounds=1)

    assert not suite.is_locked(tmp_path)
    assert update.get("stage") == "acceptance_author"
    assert any("'100.00'" in str(item) for item in update.get("acceptance_feedback") or [])


def test_at_the_review_s_limit_the_test_goes_back_with_its_own_input(monkeypatch, tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(TRADED + OTHER)

    _, measured = _reviewed(monkeypatch, tmp_path, spec, rounds=acceptance_nodes.MAX_ACCEPTANCE_ROUNDS)

    assert measured and '"100.00"' in measured[0]
    assert '"100.00"' in spec.read_text()


def test_a_corrected_repair_is_still_locked(monkeypatch, tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(CORRECTED + OTHER)

    _reviewed(monkeypatch, tmp_path, spec, rounds=1)

    assert suite.is_locked(tmp_path)
