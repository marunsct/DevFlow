"""A run does not finish until the brief is delivered.

Every milestone review is scoped to its own milestone, and deferring a
requirement out of one is legitimate - a sprint plan exists to do exactly
that. One run's first review put both `edit` and the filter bar into
later sprints, correctly.

Nothing asked again at the end. `complete_node` returns `{"stage":
"complete"}` and nothing else, so a requirement deferred out of every
milestone in turn was never checked at all, and three completed runs shipped
with no way to edit a task: three runs.
"""

from __future__ import annotations

import types
from pathlib import Path

import pytest

from app.graph.workflow import _a_brief_requirement_the_run_never_built

BRIEF = """# Product Brief

## Acceptance Criteria
- Users can add, edit, delete tasks
"""

WITHOUT_EDIT = """
export function addTask(t) { return { t }; }
export function deleteTask(id) { return id; }
"""

WITH_EDIT = WITHOUT_EDIT + "\nexport function editTask(id, title) { return title; }\n"


def _state(tmp_path: Path, product: str, brief: str = BRIEF) -> dict:
    (tmp_path / "app.js").write_text(product, encoding="utf-8")
    (tmp_path / "index.html").write_text(
        '<!doctype html><html><body><script type="module" src="app.js"></script></body></html>',
        encoding="utf-8",
    )
    return {
        "document": types.SimpleNamespace(text=brief),
        "repository": types.SimpleNamespace(root_path=str(tmp_path)),
    }


def test_a_brief_requirement_never_built_is_reported_as_the_last_check(tmp_path) -> None:
    finding = _a_brief_requirement_the_run_never_built(_state(tmp_path, WITHOUT_EDIT))

    assert "`edit`" in finding
    assert "MUST FIX" in finding
    # The lead has to know why this arrived after an acceptance.
    assert "the last sprint is accepted and the brief is not delivered" in finding.lower()
    assert "does not finish until it passes" in finding


@pytest.mark.parametrize("state", [
    lambda root: _state(root, WITH_EDIT),
    # Nothing to check against is not a failure to deliver.
    lambda root: _state(root, WITHOUT_EDIT, ""),
    # A run that has passed everything else must not die because a check could not be executed.
    lambda root: {"document": types.SimpleNamespace(text=BRIEF), "repository": None},
    lambda root: {**_state(root, WITHOUT_EDIT), "repository": types.SimpleNamespace(root_path=str(root / "nowhere"))},
], ids=["delivered", "no-brief", "no-repository", "missing-workspace"])
def test_a_delivered_brief_or_nothing_to_check_is_silent(tmp_path, state) -> None:
    assert _a_brief_requirement_the_run_never_built(state(tmp_path)) == ""


# --- where it is asked ----------------------------------------------------


def _an_accepted_sprint(tmp_path: Path, *, sprint_index: int, sprints: int = 2, revisions: int = 0) -> dict:
    """The milestone review's node's update, accepting sprint `sprint_index` of `sprints`, on a product without edit."""
    from unittest.mock import MagicMock, patch

    from langgraph.checkpoint.memory import MemorySaver

    from app.agents.milestone_reviewer import MilestoneReviewOutput
    from app.graph import workflow

    review = MilestoneReviewOutput.model_validate({
        "status": "accepted", "acceptance_evidence": "every test passes", "documentation_reviewed": True,
        "tests_reviewed": True, "findings": [],
    })
    state = {
        **_state(tmp_path, WITHOUT_EDIT),
        "milestone_plan": types.SimpleNamespace(selected_sprint_goal="Edit", milestone_scope=[], delegated_tasks=[]),
        "sprint_plan": types.SimpleNamespace(sprints=[f"sprint {n}" for n in range(sprints)]),
        "current_sprint_index": sprint_index, "milestone_revision_count": revisions, "specialist_outputs": {},
        "decisions": [],
    }
    with patch("app.graph.workflow.create_milestone_reviewer_agent", return_value=MagicMock()), \
         patch("app.graph.workflow.build_milestone_review_request", return_value={"messages": [{"role": "user", "content": ""}]}), \
         patch("app.graph.acceptance_nodes.acceptance_text_for", return_value=""), \
         patch("app.sprint.record.definition_of_done_gaps", return_value=[]), \
         patch("app.graph.workflow._run_gated_agent", return_value={"__milestone_review__": review}):
        graph = workflow.build_workflow_graph(checkpointer=MemorySaver(), repo_root=str(tmp_path))
        return graph.nodes["milestone_review"].bound.invoke(state, {"configurable": {"thread_id": "t", "run_id": "r"}})


def test_it_is_asked_only_on_the_last_sprint(tmp_path) -> None:
    """Deferring a requirement out of a middle milestone is what a sprint plan
    is for. Asking there would turn every plan into a finding."""
    assert _an_accepted_sprint(tmp_path, sprint_index=0).get("stage") != "technical_lead"

    update = _an_accepted_sprint(tmp_path, sprint_index=1)
    assert update["stage"] == "technical_lead"
    assert "edit" in update["revision_comments"][-1].lower()


def test_it_sends_the_work_back_before_it_gives_up(tmp_path) -> None:
    """Failing a run that built most of the product would be worse than
    building the rest of it. The existing revision ceiling bounds this."""
    sent_back = _an_accepted_sprint(tmp_path, sprint_index=1, revisions=1)
    given_up = _an_accepted_sprint(tmp_path, sprint_index=1, revisions=2)

    assert sent_back["stage"] == "technical_lead" and sent_back["milestone_revision_count"] == 2
    assert given_up["stage"] == "escalation" and "edit" in given_up["escalation"]["error"].lower()
