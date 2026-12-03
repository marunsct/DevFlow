"""A run past its whole-run budget starts no new plan, wherever the plan would start.

Measured on one run: its one sprint failed three attempts and was planned again after each, and it kept going past
its budget of active minutes - the budget was read only before another sprint starts, which a sprint planned again
never reaches. Now any node handing on to a new plan (a sprint planned again, a review's send-back, an escalation's
re-plan, a release held back) is held to the budget after it finishes; past it the run ends as the sprint boundary's
stop ends it. The lead's own retries, the sprint boundary and a person's decisions are not stopped, and a person's
resume goes on to the plan that was not started.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.graph import run_fit

#: Measures of a brief inside the envelope: green, a budget of 240 active minutes.
GREEN_MEASURES = {"criteria": 6, "interface": True, "routes": 4, "database_server": "", "page_service_accounts": False,
                  "stack": "supported"}
CONFIG = {"configurable": {"thread_id": "t", "run_id": "r"}}


@pytest.fixture
def transcript(monkeypatch, tmp_path):
    """Write this run's transcript: a model call every ten minutes for the given active minutes, ending now."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "r")
    (tmp_path / "data" / "transcripts").mkdir(parents=True)

    def worked(minutes: int) -> None:
        now = datetime.now(timezone.utc)
        lines = [json.dumps({"at": (now - timedelta(minutes=minutes - step)).isoformat(), "run_id": "r",
                             "stage": "specialist_backend_0", "kind": "model_response"})
                 for step in range(0, minutes + 1, 10)]
        (tmp_path / "data" / "transcripts" / "r.jsonl").write_text("\n".join(lines) + "\n")

    return worked


def _one_sprint_tried(root, **extra) -> dict:
    """A run of one planned sprint, its first attempt failed."""
    return {"repository": SimpleNamespace(root_path=str(root)), "fit": run_fit.fit_of(GREEN_MEASURES),
            "sprint_plan": SimpleNamespace(sprints=[SimpleNamespace(goal="All of it", criteria=["AC-1"])]),
            "current_sprint_index": 0, "sprint_attempts": [{"sprint_index": 0, "status": "Failed"}], **extra}


def _an_attempt_that_ends_and_is_planned_again(tmp_path) -> dict:
    """The test round's node on the round that exhausts the sprint's attempt, its end deciding to plan it again."""
    from app.agents.specialists import SpecialistOutput
    from app.graph import end_of_attempt, workflow
    from app.sprint import RemediationCycle

    milestone = SimpleNamespace(selected_sprint_goal="All of it", milestone_scope=[], delegated_tasks=[])
    state = {**_one_sprint_tried(tmp_path, sprint_attempts=[]), "milestone_plan": milestone, "test_round": 3,
             "specialist_outputs": {}, "review_defects": [],
             "remediation": RemediationCycle(sprint_goal="All of it", attempt=2, max_attempts=3)}
    failing = workflow._the_unit_tests_fail(milestone, "AssertionError: 2 != 3")
    with patch("app.graph.acceptance_nodes.acceptance_for_round", return_value=("", [])), \
         patch("app.graph.acceptance_nodes.reopen_the_suite_for", return_value=None), \
         patch("app.graph.acceptance_nodes.beyond_repair", return_value=[]), \
         patch("app.graph.acceptance_nodes._failing_due", return_value=(["AC-1"], "npx playwright test")), \
         patch("app.graph.workflow._run_unit_tests_procedurally", return_value=(False, "AssertionError")), \
         patch("app.graph.acceptance_nodes.suite.is_locked", return_value=True), \
         patch("app.graph.acceptance_nodes.suite.last_result", return_value={"ran": True, "passed": 1, "failed": 1}), \
         patch("app.agents.specialists.what_the_files_already_prove", return_value=[]), \
         patch("app.graph.acceptance_nodes.interface_defects", return_value=[]), \
         patch("app.graph.acceptance_nodes.failing_due_defects", return_value=[]), \
         patch.object(end_of_attempt, "decide", return_value=end_of_attempt.Decision(end_of_attempt.REPLAN)), \
         patch("app.graph.workflow._run_gated_agent",
               return_value={"__test_result__": SpecialistOutput(changed_files=[], defects=[failing])}):
        graph = workflow.build_workflow_graph(checkpointer=MemorySaver(), repo_root=str(tmp_path))
        return graph.nodes["test_and_triage"].bound.invoke(state, CONFIG)


def test_a_sprint_planned_again_past_the_run_s_budget_ends_the_run_not_deliverable_for_it(tmp_path, transcript):
    transcript(300)

    update = _an_attempt_that_ends_and_is_planned_again(tmp_path)

    assert update["stage"] == "failed"
    assert update["error"].startswith("Not deliverable (budget)")
    assert "300 active minutes against 240" in update["error"] and "Sprint 1 of 1 was not planned again" in update["error"]
    assert update["run_budget_stop"]["next_stage"] == "technical_lead"


def test_inside_the_run_s_budget_the_sprint_is_planned_again(tmp_path, transcript):
    transcript(200)

    update = _an_attempt_that_ends_and_is_planned_again(tmp_path)

    assert update["stage"] == "technical_lead" and "run_budget_stop" not in update


@pytest.mark.parametrize("node, next_stage, stopped", [
    ("milestone_review", "technical_lead", True),      # a review's send-back
    ("escalation", "technical_lead", True),            # the escalation plans the sprint again for its foundation
    ("release", "technical_lead", True),               # a release held back: the last sprint goes again
    ("acceptance_review", "technical_lead", True),     # a suite locked again after its repair
    ("technical_lead", "technical_lead", False),       # the lead asked again for one plan: the stage in flight
    ("escalation_retry", "technical_lead", False),     # a person sent the stuck sprint back to be planned again
    ("user_review_sprint", "technical_lead", False),   # a person asked for changes at the sprint review
    ("change_request", "technical_lead", False),       # a person asked for a change
    ("test_and_triage", "defect_remediation", False),  # the attempt in flight goes on to its fixes
])
def test_past_the_budget_only_a_new_plan_the_run_starts_by_itself_is_stopped(tmp_path, transcript, node, next_stage,
                                                                           stopped):
    transcript(300)

    update = run_fit.held_to_the_budget(node, _one_sprint_tried(tmp_path), {"stage": next_stage, "test_round": 0})

    assert (update["stage"] == "failed") is stopped
    assert update["test_round"] == 0


def test_a_run_a_person_resumed_past_its_budget_stop_is_not_stopped_again(tmp_path, transcript):
    transcript(300)
    state = _one_sprint_tried(tmp_path, run_budget_stop={"minutes": 250.0, "budget_minutes": 240.0, "resumed": True})

    update = run_fit.held_to_the_budget("milestone_review", state, {"stage": "technical_lead"})

    assert update == {"stage": "technical_lead"}


def test_a_resume_after_the_stop_goes_on_to_the_plan_that_was_not_started(tmp_path, transcript):
    from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
    from app.graph.checkpointing import build_serializer
    from app.graph.workflow import build_workflow_graph, resume_failed_run
    from app.state import RepositoryContext

    transcript(300)
    graph = build_workflow_graph(model="fake-model", checkpointer=MemorySaver(serde=build_serializer()),
                                 repo_root=str(tmp_path))
    state = _one_sprint_tried(
        tmp_path, stage="sprint_acceptance",
        repository=RepositoryContext(root_path=str(tmp_path), branch="main", commit="abc", status="clean"),
        sprint_plan=SprintPlanOutput(sprints=[SprintDefinition(goal="All of it", user_value="v", criteria=["AC-1"])]))
    stopped = graph.invoke(state, CONFIG)

    class Resumed:
        """The compiled graph, with the resumed invoke read back instead of run (it would call the model)."""

        def __getattr__(self, name):
            return getattr(graph, name)

        def invoke(self, value, config):  # noqa: ARG002
            return graph.get_state(config).values

    resumed = resume_failed_run(Resumed(), "t")

    assert stopped["stage"] == "failed" and stopped["run_budget_stop"]["next_stage"] == "technical_lead"
    assert resumed["stage"] == "technical_lead" and resumed["error"] is None
    assert resumed["run_budget_stop"]["resumed"] is True


@pytest.mark.parametrize("stop", [
    {"why": "x", "next_stage": "technical_lead", "resumed": True},
    {"why": "x", "next_stage": "technical_lead"},  # resumed before resumes were marked
])
def test_a_run_resumed_past_its_budget_stop_that_fails_later_is_not_given_the_budget_s_verdict(stop):
    from app.server import runs

    shown = runs._the_verdict(SimpleNamespace(status="failed", completion_gaps=[]),
                              {"run_budget_stop": stop, "error": "The escalation limit was reached."})

    assert shown["verdict"] == ""


def test_a_run_standing_at_its_budget_stop_has_its_verdict():
    from app.server import runs

    shown = runs._the_verdict(SimpleNamespace(status="failed", completion_gaps=[]),
                              {"run_budget_stop": {"why": "x"}, "error": "Not deliverable (budget): x. Sprint 1 of 1 "
                                                                        "was not planned again."})

    assert shown["verdict"] == "not_deliverable_budget"
