"""A specification that never names a capability the success measures require goes back once.

The Senior Architect Reviewer is given the specification and the brief's
constraints - not its requirements - so it cannot see a feature that is not
there. The architect is given the whole intake and still drops one whenever the
intake's core workflows leave out what its success measures keep.

That is both runs of `brief_low` on 2026-09-28. Two runs
each had the success measure "Users can add, edit, and delete tasks" beside core
workflows reading add, toggle, delete and filter; neither specification named
editing (21,474 and 27,575 characters, no mention); both were approved; and the
gap surfaced at the milestone review, a full build cycle later.

The comparison is the one `app.agents.success_measures` makes for the sprint
plan: every item of an "and" list in a measure must be named in the document.
Nothing here reads a programming language.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.agents.product_manager import ProductManagerOutput
from app.agents.success_measures import capabilities_never_named
from app.graph.workflow import (
    MAX_ARCHITECTURE_REVISIONS,
    _a_success_measure_the_specification_drops,
    start_workflow,
)
from test_graph_routing import (  # noqa: F401 - `agents` is a fixture
    ScriptedAgents,
    _approved_review,
    _document,
    _graph,
    _milestone,
    _milestone_review,
    _repository,
    _security_review,
    _specialist,
    _spec,
    _stack_selector,
    _tools,
    agents,
    responds_with,
)
from app.agents.scrum_master import SprintDefinition, SprintPlanOutput

MEASURE = "Users can add, edit, and delete tasks without errors"


def _state(**extra: Any) -> dict:
    return {"product_intake": SimpleNamespace(success_measures=[MEASURE]), **extra}


@pytest.mark.parametrize(("text", "measure", "never_named"), [
    # The measured specification.
    ("addTask(tasks, title) appends a task. deleteTask(tasks, id) removes it. toggleTask flips it.", MEASURE,
     {1: ["edit"]}),
    ("addTask, editTask and deleteTask are pure functions.", MEASURE, {}),
    # Word starts only: 'startEdit' names it, 'credit' does not.
    ("addTask, updateTask via startEdit(), deleteTask", MEASURE, {}),
    ("addTask, deleteTask, a credit card", MEASURE, {1: ["edit"]}),
    # A live false positive: a plan filtering "active" and "completed" was handed back for not saying "active-only".
    ("Filter by active or completed status",
     "Filter functionality accurately shows all, active-only, or completed-only tasks", {}),
    # 'real' is not 'real-time'; erring this way only means not flagging.
    ("real data, offline mode", "Updates arrive in real-time and offline", {1: ["real-time"]}),
    # A plan was handed back twice for never delivering "runs", though it said "Run comprehensive E2E tests".
    ("Run comprehensive E2E tests on Chrome and Firefox, and confirm the code stays under 500 lines.",
     "Code stays under 500 lines and runs on latest Chrome and Firefox browsers.", {}),
    ("Polish the page.", "Code stays under 500 lines and runs on latest Chrome and Firefox browsers.",
     {1: ["lines", "runs", "Chrome", "Firefox"]}),
    # "for mobile and desktop" names two places one thing must hold: two plans were handed back for "desktop".
    ("Add a responsive layout with a media query.", "Responsive design for mobile and desktop", {}),
    ("Polish the page.", "Responsive design for mobile and desktop", {1: ["mobile", "desktop"]}),
], ids=["measured", "named", "word-start", "inside-a-word", "hyphenated", "short-leading-word", "verb-in-another-person",
        "verb-never-named", "places-a-measure-names", "neither-thing-nor-places"])
def test_the_comparison_names_each_listed_capability_the_text_never_names(text, measure, never_named) -> None:
    assert capabilities_never_named(text, [measure]) == never_named


def test_a_spec_without_it_gets_a_major_finding_naming_it() -> None:
    finding = _a_success_measure_the_specification_drops(_state(), "addTask and deleteTask")

    assert finding is not None
    assert finding.severity == "major"
    assert "'edit'" in finding.description
    assert MEASURE in finding.description


@pytest.mark.parametrize(("state", "text"), [
    (_state(), "addTask, editTask, deleteTask"),
    (_state(specification_coverage_checked=True), "addTask and deleteTask"),  # only once per run
    # Never on the revision that would end the run: the sprint-plan check and the milestone review are still behind it.
    (_state(architecture_revision_count=MAX_ARCHITECTURE_REVISIONS - 1), "addTask and deleteTask"),
    ({"product_intake": SimpleNamespace(success_measures=[])}, "anything"),
], ids=["names-it", "already-checked", "last-revision", "no-measures"])
def test_no_finding_when_named_already_checked_on_the_last_revision_or_without_measures(state, text) -> None:
    assert _a_success_measure_the_specification_drops(state, text) is None


def _script(agents: ScriptedAgents, *specs: Any) -> None:
    agents.script(
        "product_manager",
        [responds_with(ProductManagerOutput(product_name="Todo", success_measures=[MEASURE]))],
    )
    agents.script("tools_models", [responds_with(_tools())])
    agents.script("stack_selector", [responds_with(_stack_selector())])
    agents.script("principal_architect", [responds_with(s) for s in specs])
    agents.script("architecture_review", [responds_with(_approved_review()) for _ in specs])
    agents.script(
        "scrum_master",
        [
            responds_with(
                SprintPlanOutput(
                    sprints=[
                        SprintDefinition(
                            goal="Sprint 1: tasks",
                            user_value="Users manage tasks",
                            in_scope=["Add, edit and delete tasks"],
                        )
                    ],
                    success_measure_coverage=["1: Sprint 1"],
                )
            )
        ],
    )
    agents.script("technical_lead", [responds_with(_milestone("backend"))])
    agents.script("specialist_backend", [responds_with(_specialist())])
    agents.script("specialist_testing", [responds_with(_specialist())])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])


class TestTheWorkflow:
    def test_an_approved_spec_that_drops_it_goes_back_to_the_architect(
        self, agents: ScriptedAgents, tmp_path: Any
    ) -> None:
        _script(agents, _spec(scope="Users add and delete tasks"), _spec(scope="Users add, edit and delete tasks"))

        state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-spec-drops")

        assert len(agents.requests["principal_architect"]) == 2
        revision = agents.last_request_text("principal_architect")
        assert "never mentions a capability" in revision
        assert "'edit'" in revision
        assert state["stage"] == "complete", state.get("error")

    def test_a_spec_that_names_it_goes_straight_through(self, agents: ScriptedAgents, tmp_path: Any) -> None:
        _script(agents, _spec(scope="Users add, edit and delete tasks"))

        state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-spec-ok")

        assert len(agents.requests["principal_architect"]) == 1
        assert state["stage"] == "complete", state.get("error")

    def test_an_architect_that_drops_it_twice_is_not_looped_on(
        self, agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Fast delivery: thorough delivery asks the check again on every review until it no longer finds it
        # (`app.graph.design_gate`).
        monkeypatch.setenv("DELIVERY_MODE", "fast")
        _script(agents, _spec(scope="Users add and delete tasks"), _spec(scope="Users add and delete tasks"))

        state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-spec-twice")

        assert len(agents.requests["principal_architect"]) == 2
        assert state["stage"] == "complete", state.get("error")
