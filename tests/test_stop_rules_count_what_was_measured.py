"""A run of more than one sprint is stopped only on what was measured of it (LF.2399, LF.2400, LF.2401).

Measured on the capability lane's medium runs: the "more than half deferred" rule counted four criteria an earlier
sprint had accepted at 24 of 24, because a later sprint's page tests carried their tags; the cap of three escalations
was counted for the whole run, so a run whose every sprint ended at one escalation stopped at its release with 89 of 92
locked tests passing; and a stop after an accepted sprint delivered that sprint's commit while the best attempt passed
every test it passed and many more.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
from app.graph import accepted_sprints, escalation

BRIEF = "# Brief\n## Features\n" + "".join(f"- Feature {n}\n" for n in range(1, 9))
CONFIG = {"configurable": {"thread_id": "t"}}


def _plan() -> SprintPlanOutput:
    return SprintPlanOutput(sprints=[
        SprintDefinition(goal="Sprint 1", user_value="v", criteria=["AC-1", "AC-2", "AC-3", "AC-4"]),
        SprintDefinition(goal="Sprint 2", user_value="v", criteria=["AC-5", "AC-6", "AC-7", "AC-8"]),
    ])


def _measured(root: Path, outcomes: dict[str, bool]) -> None:
    """The locked suite holding `outcomes`' tests (name -> passed), measured."""
    spec = root / "notes" / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text("".join(f"test('{name}', ()=>{{}});\n" for name in outcomes))
    suite.lock(root)
    report = junit.Report(found=True, tests=[
        junit.TestResult(name=name, outcome="passed" if passed else "failed", message="" if passed else "boom")
        for name, passed in outcomes.items()])
    suite._judged(root, suite.AcceptanceResult(ran=True, command="npm run test:acceptance", report=report), True)


SPRINT_ONE = {f"[AC-{n}] its own test": True for n in range(1, 5)}


def _sprint_two(root: Path, *, own_tests_fail_again: bool = False, all_of_sprint_two_fails: bool = False) -> None:
    """Sprint 1 accepted with all its tests passing and kept; sprint 2's page tests, carrying AC-1 and AC-2's tags
    too, fail beside three of sprint 2's own criteria: five of eight criteria fail."""
    (root / ".project-directory").write_text("notes\n")
    suite.save_criteria(root, number(BRIEF))
    _measured(root, SPRINT_ONE)
    accepted_sprints.record(root, 1)
    _measured(root, {
        **SPRINT_ONE, "[AC-1] its own test": not own_tests_fail_again, "[AC-3] its own test": not own_tests_fail_again,
        "[AC-5][AC-1] the page form": False, "[AC-6][AC-2] the page list": False,
        "[AC-7] its own test": False, "[AC-8] its own test": not all_of_sprint_two_fails,
    })


def _state(root: Path, **extra: Any) -> dict[str, Any]:
    return {
        "repository": SimpleNamespace(root_path=str(root)), "sprint_plan": _plan(), "current_sprint_index": 1,
        "sprint_attempts": [{"sprint_index": 0, "status": "Completed"}, {"sprint_index": 1, "status": "Failed"}],
        "escalation": {"error": "Sprint 'Sprint 2' was re-planned 3 times and still could not be accepted"},
        **extra,
    }


def test_criteria_an_earlier_sprint_accepted_are_not_lost_to_a_later_sprint_s_tests(tmp_path) -> None:
    _sprint_two(tmp_path)

    update = escalation.escalation(_state(tmp_path), CONFIG, None)

    assert update["stage"] == "release"
    assert update["decisions"][-1]["decision"] != "stop the run"


def test_earlier_criteria_whose_own_tests_fail_again_are_counted(tmp_path) -> None:
    _sprint_two(tmp_path, own_tests_fail_again=True)

    update = escalation.escalation(_state(tmp_path), CONFIG, None)

    assert update["stage"] == "failed" and update["decisions"][-1]["decision"] == "stop the run"
    assert "Not counted: AC-2, accepted in an earlier sprint" in update["decisions"][-1]["rationale"]


@pytest.mark.parametrize("recorded, stage", [(True, "release"), (False, "failed")])
def test_without_a_record_of_the_accepted_sprint_every_failing_criterion_counts(tmp_path, recorded, stage) -> None:
    """Sprint 2's four criteria are half the product; AC-1 and AC-2, each failing one test of two, make it more."""
    _sprint_two(tmp_path, all_of_sprint_two_fails=True)
    if not recorded:
        (tmp_path / accepted_sprints.FILE).unlink()

    update = escalation.escalation(_state(tmp_path), CONFIG, None)

    assert update["stage"] == stage


def test_the_accepted_sprint_s_passes_are_kept_as_it_advances(tmp_path) -> None:
    from workflow_nodes import run_node

    (tmp_path / ".project-directory").write_text("notes\n")
    suite.save_criteria(tmp_path, number(BRIEF))
    _measured(tmp_path, {**SPRINT_ONE, "[AC-4] its own test": False})

    run_node("sprint_advance", {"repository": SimpleNamespace(root_path=str(tmp_path)), "sprint_plan": _plan(),
                                "current_sprint_index": 0}, str(tmp_path), {})

    assert accepted_sprints.passed_at(tmp_path, 1) == {f"[AC-{n}] its own test" for n in range(1, 4)}


# --- the escalation cap counts for each sprint --------------------------------------------------------------------


def _one_failing(root: Path) -> None:
    (root / ".project-directory").write_text("notes\n")
    suite.save_criteria(root, number(BRIEF))
    _measured(root, {f"[AC-{n}] its own test": n != 8 for n in range(1, 9)})


def test_a_fourth_escalation_of_the_run_in_its_second_sprint_does_not_stop_it(tmp_path) -> None:
    _one_failing(tmp_path)

    update = escalation.escalation(
        _state(tmp_path, escalation_count=3, escalations_by_sprint={"1": 1, "2": 2}), CONFIG, None)

    assert update["stage"] == "release"
    assert update["escalation_count"] == 4 and update["escalations_by_sprint"] == {"1": 1, "2": 3}


def test_a_fourth_escalation_in_one_sprint_stops_the_run(tmp_path) -> None:
    _one_failing(tmp_path)

    update = escalation.escalation(
        _state(tmp_path, escalation_count=4, escalations_by_sprint={"1": 1, "2": 3}), CONFIG, None)

    assert update["stage"] == "failed"
    assert update["decisions"][-1]["rationale"] == "3 escalations already in sprint 2; the run is not converging."


def test_the_kept_record_is_plain_json(tmp_path) -> None:
    _sprint_two(tmp_path)

    kept = json.loads((tmp_path / accepted_sprints.FILE).read_text())

    assert sorted(kept["1"]["passed"]) == sorted(SPRINT_ONE) and "commit" in kept["1"]
