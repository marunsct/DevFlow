"""A milestone revision's work order on a file the best attempt keeps goes to its builder, not counted done (LF.1760).

Measured on two runs: after a re-plan, a milestone review sent adopted advice back as not built; the lead's revision
gave each item a work order on the product's existing files, fast delivery's drafting left those files as the best
attempt had them and recorded every such work order as done, no builder started, and the items shipped as open gaps
"still not built after its one send-back".
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app import delivery
from app.agents.specialists import SpecialistOutput
from app.graph import best_attempt, drafting, workflow


def _dispatched(tmp_path, monkeypatch, *, revision: bool, asked: str = "", earlier: list[dict] | None = None) -> dict:
    monkeypatch.setattr(delivery, "fast", lambda environment=None: True)
    monkeypatch.setattr(workflow, "_the_run_approves_its_own_writes", lambda run_id: True)
    monkeypatch.setattr(best_attempt, "files_the_best_attempt_already_has",
                        lambda root, paths, replans: {"src/store.ts"})
    tasks = [SimpleNamespace(files=["src/store.ts"], specialist_role="database", task_description=asked),
             SimpleNamespace(files=["src/new.ts"], specialist_role="backend")]
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "milestone_plan": SimpleNamespace(delegated_tasks=tasks),
        "technical_specification": object(),
        "specialist_outputs": {},
        "sprint_replan_count": 1,
        "plan_is_a_revision": revision,
        "sprint_plan_orders": earlier or [],
    }

    def draft(tasks, *args, kept=None, **kwargs):
        # What drafting returns: the kept file's order done with nothing written, the new file's order drafted.
        return {0: SpecialistOutput(changed_files=[], decisions=["`src/store.ts` was left as the best attempt had it."]),
                1: SpecialistOutput(changed_files=["src/new.ts"])}

    with patch.object(drafting, "with_tests_the_specification_plans", lambda tasks, spec: (tasks, [])), \
         patch.object(drafting, "in_work_orders_of_at_most", lambda tasks: (tasks, 0)), \
         patch.object(drafting, "draft_work_orders", draft):
        graph = workflow.build_workflow_graph(checkpointer=MemorySaver(), repo_root=str(tmp_path))
        return graph.nodes["specialist_dispatch"].bound.invoke(state, {"configurable": {"thread_id": "t", "run_id": "r"}})


@pytest.mark.parametrize(("revision", "counted_done"), [
    (True, {"specialist_backend_1"}),
    (False, {"specialist_database_0", "specialist_backend_1"}),
], ids=["a revision leaves it to its builder", "a re-plan still counts it done"])
def test_a_work_order_on_a_kept_file_is_counted_done_only_outside_a_revision(tmp_path, monkeypatch, revision,
                                                                            counted_done):
    update = _dispatched(tmp_path, monkeypatch, revision=revision)

    assert set(update.get("specialist_outputs") or {}) == counted_done


STORE = "Create the store that keeps bookmarks in a database table and lists them by date."


@pytest.mark.parametrize(("asked", "counted_done"), [
    (STORE + " Reject a second bookmark whose address already exists, answering conflict.", {"specialist_backend_1"}),
    ("Create the store: it keeps bookmarks in the database table, listing them by date.",
     {"specialist_database_0", "specialist_backend_1"}),
], ids=["new work goes to its builder", "the same work in other words is done"])
def test_a_re_plan_s_order_on_a_kept_file_is_done_only_when_it_asks_nothing_new(tmp_path, monkeypatch, asked,
                                                                                counted_done):
    """Measured on two runs outside a hold: a re-plan ordered a test, or a review's change, in a file the best attempt
    kept; the order was recorded as done and the product went out without it."""
    update = _dispatched(tmp_path, monkeypatch, revision=False, asked=asked,
                         earlier=[{"src/store.ts": STORE}, {"src/store.ts": asked}])

    assert set(update.get("specialist_outputs") or {}) == counted_done


def test_a_plan_that_follows_a_release_hold_is_a_revision_and_each_plan_s_orders_are_kept(tmp_path):
    """Measured on six holds: the hold clears the plan it sends back, so its work orders were counted done on the files
    the best attempt kept, no builder started, and the findings shipped."""
    from workflow_nodes import a_lead, a_plan, a_work_order

    held, _ = a_lead(tmp_path, a_plan(a_work_order("database", "Ignore duplicate ids", ["src/store.ts"])), state={
        "milestone_plan": None, "release_attempts": 1, "revision_comments": ["A finding is still open"],
        "sprint_plan_orders": [{"src/store.ts": STORE}]})

    assert held["plan_is_a_revision"] is True
    assert [list(plan) for plan in held["sprint_plan_orders"]] == [["src/store.ts"], ["src/store.ts"]]
    assert "Ignore duplicate ids" in held["sprint_plan_orders"][1]["src/store.ts"]


def test_the_lead_s_plan_says_whether_it_revises_the_sprint(tmp_path):
    from workflow_nodes import a_lead, a_plan, a_work_order

    earlier = a_plan(a_work_order("database", "Build the store", ["src/store.ts"]))
    revised = a_plan(a_work_order("database", "Ignore duplicate ids when the store loads", ["src/store.ts"]))

    asked_again, _ = a_lead(tmp_path, revised, state={"milestone_plan": earlier,
                                                      "revision_comments": ["DB-9 is due and not built"]})
    first, _ = a_lead(tmp_path, earlier)

    assert (asked_again["plan_is_a_revision"], first["plan_is_a_revision"]) == (True, False)
