"""Sprint 1 of a plan holds the whole walking skeleton the specification asks for, or is planned again once (LF.2133).

Measured on a medium run: the plan left the page, the store's migrations and the container file to its last sprint;
the page was never served in 30 hours, and every page test failed from sprint 1 to the end. The planner is told the
skeleton (LF.2112); now the plan is checked: a sprint 1 of a plan of more than one sprint that names no served page
when the product has one, no first migration when the specification names migrations, or no container file when it
names one, goes back to the scrum master once with what it left out named. A second such plan goes on.
"""
from __future__ import annotations

import re
from types import SimpleNamespace
from unittest.mock import MagicMock

from workflow_nodes import a_specification, run_node

from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
from app.graph import plan_gate

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: A specification that names migrations and a container file.
SPECIFICATION = a_specification(
    data_flows=["The schema is changed only through Alembic migrations, run at start."],
    deployment=["A Dockerfile builds the service; docker-compose.yml starts it beside PostgreSQL."])
BARE = SprintPlanOutput(sprints=[
    SprintDefinition(goal="Accounts", user_value="v", in_scope=["Sign-up and sign-in routes"]),
    SprintDefinition(goal="Records", user_value="v", in_scope=["Create and list records", "The page at /"]),
])
WHOLE = SprintPlanOutput(sprints=[
    SprintDefinition(goal="Walking skeleton", user_value="v", in_scope=[
        "The first Alembic migration", "The Dockerfile and compose file", "The built page served at /",
        "Sign-up and sign-in routes"]),
    BARE.sprints[1],
])


def _planned(tmp_path, plan, *, asked_before=None, kind="fullstack", specification=SPECIFICATION):
    asked: list[str] = []

    def gated(state, config, *, initial_request, output_key, **kwargs):
        asked.append(initial_request["messages"][-1]["content"])
        return {output_key: plan}

    update = run_node("scrum_master", {
        "repository": SimpleNamespace(root_path=str(tmp_path)), "product_intake": {"product_name": "Board"},
        "technical_specification": specification,
        "stack_selection": SimpleNamespace(technology_stack=SimpleNamespace(product_kind=kind)),
        **({"sprint_plan_skeleton_missing": asked_before} if asked_before else {}),
    }, str(tmp_path), {
        "app.graph.workflow.create_scrum_master_agent": lambda **kwargs: MagicMock(),
        "app.graph.workflow._run_gated_agent": gated,
    })
    return update, asked


def test_a_sprint_one_missing_its_page_migration_and_container_goes_back_once_naming_them(tmp_path):
    update, _ = _planned(tmp_path, BARE)

    assert update["stage"] == "scrum_master"
    assert update["sprint_plan_skeleton_missing"] == [
        "the product's page served at its address", "the first migration of the store", "the container file"]


def test_the_second_plan_is_told_what_was_missing_and_goes_on_whatever_it_holds(tmp_path):
    missing = ["the first migration of the store", "the container file"]

    update, asked = _planned(tmp_path, BARE, asked_before=missing)

    assert "Your last plan's sprint 1 leaves out" in asked[0]
    assert "the first migration of the store; the container file" in asked[0]
    assert update.get("stage") != "scrum_master" and update["current_sprint_index"] == 0 and update["sprint_plan_skeleton_missing"] == []
    assert not BANNED.search(plan_gate.the_skeleton_s_missing_parts(missing))


def test_a_sprint_one_that_names_each_goes_on(tmp_path):
    update, _ = _planned(tmp_path, WHOLE)

    assert update.get("stage") != "scrum_master" and update["current_sprint_index"] == 0


def test_a_service_whose_specification_names_neither_is_asked_for_nothing(tmp_path):
    update, _ = _planned(tmp_path, BARE, kind="http_api", specification=a_specification())

    assert update.get("stage") != "scrum_master" and update["current_sprint_index"] == 0


def test_a_plan_of_one_sprint_is_its_own_skeleton(tmp_path):
    update, _ = _planned(tmp_path, SprintPlanOutput(sprints=[BARE.sprints[0]]))

    assert update.get("stage") != "scrum_master" and update["current_sprint_index"] == 0
