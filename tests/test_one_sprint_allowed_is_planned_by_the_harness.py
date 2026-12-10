"""Where the delivery allows one sprint, the harness writes the sprint plan: no planning call, no coverage send-back.

Measured over a batch of 15 small-brief runs: 13 plans were one sprint because fast delivery caps a product of up
to 20 criteria at one, and each still cost two or three planning calls. The success-measure coverage check sent
the plan back in 12 of 16 cases for one word of a measure ("matches", "exist") although the one sprint held every
criterion. The plan's content is fixed by the cap: every criterion, every success measure and every adopted advice
item in sprint 1.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.agents.product_manager import ProductManagerOutput
from app.agents.scrum_master import (
    SprintDefinition,
    SprintPlanOutput,
    a_plan_the_harness_writes,
    only_one_sprint_is_allowed,
)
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
    _spec,
    _specialist,
    agents,
    responds_with,
)

MEASURES = [
    "Users can add, edit, and delete notes",
    "Searching shows the notes whose title matches",
]

#: A plan of the shape that was sent back: one sprint, and one word of a measure ("edit") named nowhere.
ONE_WORD_SHORT = SprintPlanOutput(
    sprints=[SprintDefinition(goal="Notes service", user_value="v", in_scope=["Add and delete notes", "Search"])],
    success_measure_coverage=["1: Sprint 1", "2: Sprint 1"],
)


def _script(agents: ScriptedAgents) -> None:
    _script_through_architecture(agents, _approved_review())
    agents.script(
        "product_manager", [responds_with(ProductManagerOutput(product_name="Notes", success_measures=MEASURES))],
    )
    agents.script("principal_architect", [responds_with(_spec(scope="Add, edit and delete notes; search by title"))])
    agents.script("scrum_master", [responds_with(ONE_WORD_SHORT), responds_with(ONE_WORD_SHORT)])
    agents.script("technical_lead", [responds_with(_milestone("backend"))])
    agents.script("specialist_backend", [responds_with(_specialist())])
    agents.script("specialist_testing", [responds_with(_specialist())])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])


def _with_criteria(monkeypatch: pytest.MonkeyPatch, *ids: str) -> None:
    from app.acceptance import suite
    from app.acceptance.criteria import Criterion

    criteria = [Criterion(id=ident, text=f"criterion {ident}", source="brief") for ident in ids]
    monkeypatch.setattr(suite, "criteria", lambda root: list(criteria))
    monkeypatch.setattr(suite, "deferred", lambda root: {})


def test_a_delivery_that_allows_one_sprint_asks_no_planner(
    agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DELIVERY_MODE", "fast")
    _with_criteria(monkeypatch, "AC-1", "AC-2", "AC-3")
    _script(agents)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-one-sprint")

    assert agents.requests["scrum_master"] == []
    plan = state["sprint_plan"]
    assert len(plan.sprints) == 1
    assert plan.sprints[0].criteria == ["AC-1", "AC-2", "AC-3"]
    assert plan.open_questions == [], "a plan the delivery fixes is not a gap the release lists"
    assert not any("sprint plan" in str(issue).lower() for issue in state.get("known_issues") or [])


def test_a_delivery_that_allows_more_sprints_still_asks_the_planner(
    agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Thorough delivery allows two sprints for three criteria: the plan is the planner's, checked as before."""
    _with_criteria(monkeypatch, "AC-1", "AC-2", "AC-3")
    _script(agents)

    start_workflow(_graph(), _document(), _repository(tmp_path), "run-two-sprints")

    assert len(agents.requests["scrum_master"]) == 2
    assert "no sprint delivers: edit" in agents.last_request_text("scrum_master")


@pytest.mark.parametrize(("count", "fast", "one"), [
    (3, True, True),
    (20, True, True),
    (21, True, False),  # fast delivery allows two sprints past 20 criteria
    (3, False, False),  # thorough delivery allows two sprints from the first criterion
    (0, True, False),  # no criteria: nothing to write the plan from, so the planner is asked
])
def test_one_sprint_is_allowed_only_where_the_delivery_caps_it_at_one(count: int, fast: bool, one: bool) -> None:
    assert only_one_sprint_is_allowed(count, fast=fast) is one


def test_the_one_sprint_plan_carries_every_adopted_advice_item_and_no_gap() -> None:
    from app.acceptance.criteria import Criterion

    plan = a_plan_the_harness_writes(
        [Criterion(id="AC-1", text="Notes are listed", source="brief")], ["Users can list notes"], ["app/main.py"],
        "Notes", advice=["UX-2", "DB-1"], because_one_sprint_is_allowed=True,
    )

    assert plan.sprints[0].advice == ["UX-2", "DB-1"]
    assert plan.sprints[0].criteria == ["AC-1"]
    assert plan.success_measure_coverage == ["1: Sprint 1"]
    assert plan.open_questions == []
