"""A test round whose due criteria and unit tests all pass, with nothing proven wrong, ends without a model call.

It used to hand every round to an agent for up to 15 turns. Unknown is not passed, though: no unit command, a suite
run that wrote no report, or no locked suite still goes to the testing role.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.agents.specialists import SpecialistOutput
from app.graph.workflow import _run_unit_tests_procedurally, build_workflow_graph


def _a_round(tmp_path, *, failing_due=(), unit=(True, ""), locked=True, last_run=None):
    """Run the test round with the suite's and the unit tests' answers given; (its update, the model-call stub)."""
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "milestone_plan": SimpleNamespace(selected_sprint_goal="Build features", milestone_scope=[], delegated_tasks=[]),
        "test_round": 1,
        "specialist_outputs": {},
        "review_defects": [],
        "current_sprint_index": 0,
    }
    with patch("app.graph.acceptance_nodes.acceptance_for_round", return_value=("", [])), \
         patch("app.graph.acceptance_nodes.reopen_the_suite_for", return_value=None), \
         patch("app.graph.acceptance_nodes.beyond_repair", return_value=[]), \
         patch("app.graph.acceptance_nodes._failing_due", return_value=(list(failing_due), "npm test")), \
         patch("app.graph.workflow._run_unit_tests_procedurally", return_value=unit), \
         patch("app.graph.acceptance_nodes.suite.is_locked", return_value=locked), \
         patch("app.graph.acceptance_nodes.suite.last_result", return_value=last_run), \
         patch("app.agents.specialists.what_the_files_already_prove", return_value=[]), \
         patch("app.graph.acceptance_nodes.interface_defects", return_value=[]), \
         patch("app.graph.acceptance_nodes.failing_due_defects", return_value=[]), \
         patch("app.graph.workflow._run_gated_agent", return_value={"__test_result__": SpecialistOutput()}) as model:
        graph = build_workflow_graph(checkpointer=MemorySaver(), repo_root=str(tmp_path))
        update = graph.nodes["test_and_triage"].bound.invoke(state, {"configurable": {"thread_id": "t", "run_id": "r"}})
    return update, model


def test_an_all_green_round_ends_without_a_model_call(tmp_path) -> None:
    update, model = _a_round(tmp_path, last_run={"ran": True})

    assert not model.called
    assert update.get("stage") in ("security_review", "is_sprint_acceptable")


@pytest.mark.parametrize("failing_due, unit, locked, last_run", [
    (["criterion-1"], (False, "error"), True, {"ran": True}),
    ([], (None, "no unit test command is recorded for this project"), True, {"ran": True}),
    ([], (True, ""), True, {"ran": False}),
    ([], (True, ""), False, {"ran": True}),
    ([], (True, ""), True, None),
], ids=["failing", "no-unit-command", "suite-wrote-no-report", "no-locked-suite", "no-saved-run"])
def test_a_failing_or_unknown_round_is_the_testing_role_s(tmp_path, failing_due, unit, locked, last_run) -> None:
    _, model = _a_round(tmp_path, failing_due=failing_due, unit=unit, locked=locked, last_run=last_run)

    assert model.called


def test_no_unit_command_is_not_a_pass(tmp_path) -> None:
    passed, why = _run_unit_tests_procedurally(str(tmp_path))

    assert passed is None and "no unit test command" in why
