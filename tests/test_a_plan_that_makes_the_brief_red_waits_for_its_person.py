"""A sprint plan that makes the brief red waits for its person's confirmation before any building (Fable review
2026-12-10, B10).

The start asks for a person's confirmation only of a brief red as written (owner, 2026-12-04). A brief that is amber at
its start and planned in four sprints is red by the same table, and it was warned about in its notice and then built:
a run larger than anything measured, accepted with no person's yes. Now it stops before its first plan is built, says
why, and a resume - the person's yes - goes on to that plan, still held to the run's budget. A brief confirmed at its
start, and one the plan leaves inside the envelope, go on as before.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.graph import run_fit

#: A brief inside the envelope at its start (green): six criteria, an interface section, four routes.
GREEN_MEASURES = {"criteria": 6, "interface": True, "routes": 4, "database_server": "", "page_service_accounts": False,
                  "stack": "supported"}
CONFIG = {"configurable": {"thread_id": "t", "run_id": "r"}}


@pytest.fixture
def transcript(monkeypatch, tmp_path):
    """This run's transcript: ten active minutes, well inside any budget."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "r")
    (tmp_path / "data" / "transcripts").mkdir(parents=True)
    now = datetime.now(timezone.utc)
    lines = [json.dumps({"at": (now - timedelta(minutes=10 - step)).isoformat(), "run_id": "r",
                         "stage": "specialist_backend_0", "kind": "model_response"}) for step in (0, 10)]
    (tmp_path / "data" / "transcripts" / "r.jsonl").write_text("\n".join(lines) + "\n")


def _planned(root, sprints: int, **extra) -> dict:
    plan = SimpleNamespace(sprints=[SimpleNamespace(goal=f"Part {n}", criteria=[f"AC-{n}"]) for n in range(sprints)])
    return {"repository": SimpleNamespace(root_path=str(root)), "fit": run_fit.fit_of(GREEN_MEASURES),
            "sprint_plan": plan, "current_sprint_index": 0, **extra}


def test_a_plan_of_four_sprints_on_an_unconfirmed_brief_stops_before_its_first_plan_is_built(tmp_path, transcript):
    update = run_fit.held_to_the_budget("plan_review", _planned(tmp_path, 4), {"stage": "technical_lead"})

    assert update["stage"] == "failed"
    assert update["error"].startswith("Stopped for its person's confirmation")
    assert "4 sprints planned" in update["error"] and "Resume the run" in update["error"]
    assert update["run_budget_stop"]["next_stage"] == "technical_lead"


@pytest.mark.parametrize("sprints, extra", [
    (2, {}),
    (4, {"fit": {**run_fit.fit_of(GREEN_MEASURES), "confirmed": {"by": "owner", "at": "now"}}}),
    (4, {"run_budget_stop": {"why": "x", "kind": "confirmation", "next_stage": "technical_lead", "resumed": True}}),
], ids=["inside-the-envelope", "confirmed-at-its-start", "resumed-past-the-stop"])
def test_a_plan_inside_the_envelope_or_a_confirmed_brief_goes_on(tmp_path, transcript, sprints, extra):
    update = run_fit.held_to_the_budget("plan_review", _planned(tmp_path, sprints, **extra), {"stage": "technical_lead"})

    assert update == {"stage": "technical_lead"}


def test_a_resume_after_the_stop_goes_on_to_the_plan_it_held(tmp_path, transcript):
    from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
    from app.graph.checkpointing import build_serializer
    from app.graph.workflow import build_workflow_graph, resume_failed_run
    from app.state import RepositoryContext

    graph = build_workflow_graph(model="fake-model", checkpointer=MemorySaver(serde=build_serializer()),
                                 repo_root=str(tmp_path))
    plan = SprintPlanOutput(sprints=[SprintDefinition(goal=f"Part {n}", user_value="v", criteria=[f"AC-{n}"])
                                     for n in range(1, 5)])
    state = _planned(tmp_path, 4, stage="sprint_acceptance", sprint_plan=plan,
                     sprint_attempts=[{"sprint_index": 0, "status": "Failed"}],
                     repository=RepositoryContext(root_path=str(tmp_path), branch="main", commit="abc", status="clean"))
    stopped = graph.invoke(state, CONFIG)

    class Resumed:
        """The compiled graph, with the resumed invoke read back instead of run (it would call the model)."""

        def __getattr__(self, name):
            return getattr(graph, name)

        def invoke(self, value, config):  # noqa: ARG002
            return graph.get_state(config).values

    resumed = resume_failed_run(Resumed(), "t")

    assert stopped["stage"] == "failed" and stopped["error"].startswith("Stopped for its person's confirmation")
    assert resumed["stage"] == "technical_lead" and resumed["error"] is None
    assert resumed["run_budget_stop"]["resumed"] is True
