"""A database the brief asks for can be opened from a fresh install, though no server of it runs here.

Measured on three of four finished runs of one brief: PostgreSQL was asked for, no dependency file held a driver, and
the release only noted it. One specification had left it out "because no database server can run here".
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from langgraph.checkpoint.memory import MemorySaver

from app.agents.specialists import SpecialistOutput
from app.agents.stack_selector import StackSelectorOutput, TechnologyStack
from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.graph import workflow
from app.stacks import database_driver

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BRIEF = "# Board\nA service that keeps records, in PostgreSQL when a database URL is set.\n"
STACK = TechnologyStack(language="Python 3.12", framework="FastAPI", frontend_framework="", product_kind="http_api",
                        database="SQLite by default, PostgreSQL by URL", testing_framework="pytest", additional_tools=[])
ASKED = {"document": SimpleNamespace(text=BRIEF),
         "stack_selection": StackSelectorOutput(technology_stack=STACK, rationale="As the brief asks.")}


def _architect(tmp_path, *configuration: str, **state):
    from workflow_nodes import a_specification, an_architect, an_architect_state

    specification = a_specification().model_copy(update={"configuration": list(configuration)})
    update, _, _ = an_architect(an_architect_state(tmp_path, **ASKED, **state), specification, patches={
        "app.graph.workflow._the_served_files_the_plan_leaves_out": lambda spec, state: []})
    return update


def test_a_specification_with_no_driver_goes_back_for_one(tmp_path):
    update = _architect(tmp_path, "DATABASE_URL: where the records are kept; postgresql:// opens PostgreSQL")

    assert update["stage"] == "principal_architect"
    (repair,) = update["revision_comments"]
    assert "PostgreSQL (a driver such as `psycopg`" in repair
    assert database_driver.BUILT_THOUGH_NOT_TESTED_HERE in repair and not BANNED.search(repair)


def test_a_specification_that_names_one_goes_on(tmp_path):
    update = _architect(tmp_path, "psycopg 3.2 - the PostgreSQL driver")

    assert "driver" not in " ".join(update.get("revision_comments") or [])


def test_the_architect_is_told_so_before_it_writes():
    from app.agents import principal_architect

    assert database_driver.BUILT_THOUGH_NOT_TESTED_HERE in principal_architect._SYSTEM_PROMPT
    assert not BANNED.search(database_driver.BUILT_THOUGH_NOT_TESTED_HERE)


def _before_the_tests_are_written(tmp_path, requirements: str, monkeypatch) -> dict:
    """What the dispatcher does when the builder has handed over and the testing work order is next."""
    (tmp_path / "board").mkdir()
    (tmp_path / "board" / "main.py").write_text("x = 1\n")
    (tmp_path / "board" / "requirements.txt").write_text(requirements)
    ran: list[str] = []

    def gated(state, config, *, stage_name, output_key, **kwargs):
        ran.append(stage_name)
        return {output_key: SpecialistOutput(changed_files=[]), "stage": kwargs.get("next_stage")}

    monkeypatch.setenv("DELIVERY_MODE", "thorough")
    monkeypatch.setattr(workflow, "build_specialist_task_request",
                        lambda *a, **k: {"messages": [{"role": "user", "content": "the work order"}]})
    monkeypatch.setattr(workflow, "create_specialist_agent", lambda role, *a, **k: SimpleNamespace(role=role))
    monkeypatch.setattr(workflow, "_run_gated_agent", gated)
    monkeypatch.setattr("app.server.runtime_settings.effective_settings",
                        lambda: SimpleNamespace(execution_mode="linear"))
    plan = MilestonePlanOutput(selected_sprint_goal="Sprint 1", delegated_tasks=[
        SpecialistTask(specialist_role="backend", task_description="the service", acceptance_criteria=["AC-1"],
                       files=["board/main.py"]),
        SpecialistTask(specialist_role="testing", task_description="its unit tests", acceptance_criteria=["AC-1"],
                       files=["board/tests/test_main.py"]),
    ])
    graph = workflow.build_workflow_graph(checkpointer=MemorySaver(), repo_root=str(tmp_path))
    update = graph.nodes["specialist_dispatch"].bound.invoke({
        **ASKED, "repository": SimpleNamespace(root_path=str(tmp_path)), "milestone_plan": plan,
        "drafted_for_plan": True, "current_sprint_index": 0, "specialist_task_index": 1,
        "specialist_outputs": {"specialist_backend_0": SpecialistOutput(changed_files=["board/main.py"])},
    }, {"configurable": {"thread_id": "t"}})
    return {**update, "ran": ran}


def test_a_dependency_file_without_it_goes_back_to_a_builder_before_the_tests(tmp_path, monkeypatch):
    update = _before_the_tests_are_written(tmp_path, "fastapi\n", monkeypatch)

    note = update["unfinished_orders"]["specialist_backend_0"]
    assert update["ran"] == [] and "`board/requirements.txt`: no driver for PostgreSQL" in note
    assert not BANNED.search(database_driver.for_the_builders(
        {**ASKED}, tmp_path)[0])


def test_a_dependency_file_with_it_holds_nothing(tmp_path, monkeypatch):
    assert _before_the_tests_are_written(tmp_path, "fastapi\npsycopg\n", monkeypatch)["ran"] == ["specialist_testing_1"]

