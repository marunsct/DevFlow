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


def _dispatched(tmp_path, monkeypatch, *, revision: bool) -> dict:
    monkeypatch.setattr(delivery, "fast", lambda environment=None: True)
    monkeypatch.setattr(workflow, "_the_run_approves_its_own_writes", lambda run_id: True)
    monkeypatch.setattr(best_attempt, "files_the_best_attempt_already_has",
                        lambda root, paths, replans: {"src/store.ts"})
    tasks = [SimpleNamespace(files=["src/store.ts"], specialist_role="database"),
             SimpleNamespace(files=["src/new.ts"], specialist_role="backend")]
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "milestone_plan": SimpleNamespace(delegated_tasks=tasks),
        "technical_specification": object(),
        "specialist_outputs": {},
        "sprint_replan_count": 1,
        "plan_is_a_revision": revision,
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


def test_the_lead_s_plan_says_whether_it_revises_the_sprint(tmp_path):
    from workflow_nodes import a_lead, a_plan, a_work_order

    earlier = a_plan(a_work_order("database", "Build the store", ["src/store.ts"]))
    revised = a_plan(a_work_order("database", "Ignore duplicate ids when the store loads", ["src/store.ts"]))

    asked_again, _ = a_lead(tmp_path, revised, state={"milestone_plan": earlier,
                                                      "revision_comments": ["DB-9 is due and not built"]})
    first, _ = a_lead(tmp_path, earlier)

    assert (asked_again["plan_is_a_revision"], first["plan_is_a_revision"]) == (True, False)
