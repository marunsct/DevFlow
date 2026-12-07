"""A re-planned milestone dispatches its specialists again, in parallel mode as in linear.

The parallel router fans out the plan's tasks whose stage name (`specialist_{role}_{index}`) has no output yet, so a
run paused in a fan-out does not redo finished work. Nothing cleared `specialist_outputs` when the lead stored a new
plan, and a stage name carries no plan identity. Measured on one run: the lead assigned ui_ux, backend and testing
in that order every time, so the two revisions the milestone review asked for produced the same three names, every
task was already "done", and the run went straight to a test round 174ms after the plan was stored. Two planning
cycles (one of 16,959 output tokens) produced nothing; nine `defect_fix` stages did their work instead.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from app.agents.milestone_reviewer import MilestoneReviewFinding, MilestoneReviewOutput
from app.graph.workflow import start_workflow
from test_graph_routing import (  # noqa: F401 - `agents` is a fixture
    ScriptedAgents,
    _approved_review,
    _document,
    _graph,
    _milestone,
    _milestone_review,
    _repository,
    _script_through_architecture,
    _security_review,
    _specialist,
    _sprint_plan,
    agents,
    responds_with,
)

#: The roles a lead assigns, in the order it assigns them: the order makes the second plan's names collide.
ROLES = ("ui_ux", "backend", "testing")


def _in_mode(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    from app import config

    real = config.load_settings()
    monkeypatch.setattr(config, "load_settings", lambda *args, **kwargs: dataclasses.replace(real, execution_mode=mode))


def _review_asking_for_changes() -> MilestoneReviewOutput:
    return MilestoneReviewOutput(
        status="changes_required",
        findings=[MilestoneReviewFinding(
            severity="blocking", category="correctness",
            description="The filter controls are on the page and nothing reads them.",
            affected_files=["app/index.html"], required_remediation="Wire the filter controls to the render path.",
        )],
        acceptance_evidence="Filtering does not work.", documentation_reviewed=True, tests_reviewed=True,
    )


def _script_a_sprint_sent_back_once(agents: ScriptedAgents, first: tuple, revised: tuple) -> None:
    """One milestone, a review that asks for changes, then a clean second pass."""
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone(*first)), responds_with(_milestone(*revised))])
    for role in {*first, *revised}:
        # Four each: two sprint passes, plus the verification round for testing.
        agents.script(f"specialist_{role}", [responds_with(_specialist())] * 4)
    agents.script("milestone_reviewer", [responds_with(_review_asking_for_changes()), responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())] * 2)


@pytest.mark.parametrize("mode", ["parallel", "linear"])
def test_each_specialist_runs_for_the_revision_as_well_as_the_first_plan(
    agents: ScriptedAgents, monkeypatch: pytest.MonkeyPatch, tmp_path: Any, mode: str
) -> None:
    _in_mode(monkeypatch, mode)
    _script_a_sprint_sent_back_once(agents, ROLES, ROLES)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-replan")

    assert state["stage"] != "failed", state.get("error")
    assert len(agents.requests["technical_lead"]) == 2, "the review did not send the sprint back, so this proves nothing"
    for role in ROLES:
        assert len(agents.requests[f"specialist_{role}"]) >= 2, f"specialist_{role}: the revision was never dispatched"


def test_a_revision_that_moves_one_role_still_dispatches_the_others(
    agents: ScriptedAgents, monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    """Measured on another run's second sprint: the first plan ran ui_ux at 0 and testing at 1; the revision's index 1
    was backend, which ran, while ui_ux at 0 - unchanged and still needed - matched the first plan's name and did not."""
    _in_mode(monkeypatch, "parallel")
    _script_a_sprint_sent_back_once(agents, ("ui_ux", "testing"), ("ui_ux", "backend"))

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-partial")

    assert state["stage"] != "failed", state.get("error")
    assert len(agents.requests["specialist_ui_ux"]) >= 2
    assert len(agents.requests["specialist_backend"]) >= 1
