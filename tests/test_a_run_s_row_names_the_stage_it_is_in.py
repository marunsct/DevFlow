"""A run's row names the stage it has just entered, not the last one that paused.

The row was written only at a pause or the end; a run that went through five
stages without a pause showed "Auto-approving: acceptance_author_1" for an hour.

LF.1715-1716, measured on two live runs after a deploy (pause at a stage boundary, then resume): the row still said
`awaiting_approval:<a stage>` - the last gate the runner's loop had turned, minutes before - while the run was
dispatching specialists or fixing a defect. Two causes: only role stages named themselves on the row, so the CI gate,
the test rounds and the fix dispatch left it as it was; and the pause saved the worker's own copy of the run, whose
stage was that gate, back over the row. On resume an unattended run whose row names a gate answers that gate, so the
old gate was answered again on a run not parked on any.
"""

from __future__ import annotations

import inspect
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.agents.approval import approve_write_decision
from app.graph import workflow
from app.graph.workflow import RunCancelled
from app.server import run_store
from app.server.events import EventBus


def test_entering_a_stage_names_it_on_the_running_run_s_row(monkeypatch):
    named = []

    class _Store:
        def record_stage(self, run_id, stage, meaning, updated_at):
            named.append((run_id, stage, meaning))
            return True

    monkeypatch.setattr(run_store.RunStore, "shared", classmethod(lambda cls: _Store()))

    workflow._name_the_stage_on_the_run("run-x", "technical_lead")

    assert named and named[0][:2] == ("run-x", "technical_lead") and named[0][2]


def test_a_store_that_cannot_answer_never_stops_the_stage(monkeypatch):
    def broken(cls):
        raise RuntimeError("no database")

    monkeypatch.setattr(run_store.RunStore, "shared", classmethod(broken))

    workflow._name_the_stage_on_the_run("run-x", "technical_lead")


def test_only_a_running_row_is_changed():
    source = inspect.getsource(run_store.RunStore.record_stage)
    assert "AND status = 'running'" in source


def test_every_stage_names_itself(tmp_path, monkeypatch):
    from types import SimpleNamespace

    named = []
    monkeypatch.setattr(workflow, "_name_the_stage_on_the_run", lambda run_id, stage: named.append((run_id, stage)))
    agent = SimpleNamespace(invoke=lambda request, config=None: {"messages": [], "structured_response": "answer"},
                            get_state=lambda config: SimpleNamespace(values={}, next=()))

    workflow._run_gated_agent(
        {"stage": "technical_lead", "repository": SimpleNamespace(root_path=str(tmp_path))},
        {"configurable": {"thread_id": "outer", workflow.APP_RUN_ID_KEY: "run-x"}},
        stage_name="technical_lead", agent=agent, initial_request={"messages": [{"role": "user", "content": "plan"}]},
        output_key="out", next_stage="next",
    )

    assert named == [("run-x", "technical_lead")]


OLD_GATE = "awaiting_approval:specialist_testing_2"


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.redis_client import reset_clients
    from app.server.runner import WorkflowRunner

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    return WorkflowRunner(EventBus(), run_store=run_store)


def _a_run(runner, *, auto_approve: bool = True, stage: str = OLD_GATE, status: str = "running"):
    """A run whose row and worker copy both name `stage`, as the copy loaded at the start of a segment does."""
    record = runner.register_run(
        run_id="run-row", thread_id="thread-row", document_names=["brief.md"], document_paths=["/tmp/brief.md"],
        owner="alice", tenant_id="acme", auto_approve=auto_approve,
    )
    record.status = status
    record.current_stage = stage
    runner.run_store.save(record)
    return runner.run_store.load("run-row")


class _Graph:
    """The compiled graph at its edge: a checkpoint holding `stage`, and an invoke that does `on_invoke`."""

    def __init__(self, stage: str, on_invoke):
        self.stage = stage
        self.inputs: list = []
        self._on_invoke = on_invoke

    def get_state(self, config):
        return SimpleNamespace(values={"stage": self.stage}, next=())

    def invoke(self, value, config=None, **kwargs):
        self.inputs.append(value)
        return self._on_invoke()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def test_a_pause_after_the_graph_moved_on_keeps_the_stage_it_named(runner, monkeypatch):
    from app.server import runner as runner_module

    record = _a_run(runner)

    def fixing_then_paused():
        runner.run_store.record_stage("run-row", "defect_fix_2_0", "Fixing one defect.", _now())
        runner.run_store.request_pause("run-row", _now())
        raise RunCancelled("run-row")

    monkeypatch.setattr(runner_module, "build_workflow_graph", lambda **kw: _Graph("defect_remediation", fixing_then_paused))

    await runner._run_loop(record, document=None, repository=None, resume=True)

    stored = runner.run_store.load("run-row")
    assert (stored.status, stored.current_stage) == ("paused", "defect_fix_2_0")


async def test_a_resume_answers_no_gate_the_checkpoint_is_not_parked_on(runner, monkeypatch):
    """The row names an old gate; the checkpoint is mid-stage. The graph must be resumed, not handed a decision."""
    from app.server import runner as runner_module

    record = _a_run(runner)

    def stopped():
        runner.run_store.request_pause("run-row", _now())
        raise RunCancelled("run-row")

    graph = _Graph("defect_remediation", stopped)
    monkeypatch.setattr(runner_module, "build_workflow_graph", lambda **kw: graph)

    await runner._run_loop(record, document=None, repository=None, resume=True)

    assert graph.inputs == [None]


async def test_a_resume_still_answers_the_gate_its_checkpoint_is_parked_on(runner, monkeypatch):
    from app.server import runner as runner_module

    record = _a_run(runner, stage="specialist_testing_2")

    def stopped():
        runner.run_store.request_pause("run-row", _now())
        raise RunCancelled("run-row")

    graph = _Graph(OLD_GATE, stopped)
    monkeypatch.setattr(runner_module, "build_workflow_graph", lambda **kw: graph)

    await runner._run_loop(record, document=None, repository=None, resume=True)

    assert len(graph.inputs) == 1 and graph.inputs[0]["pending_decision"]["type"] == "approve"


@pytest.mark.parametrize(
    ("checkpoint", "status", "stage"),
    [
        # A later stage raised: the gate was answered, and nobody is asked again.
        ("ci_gate", "failed", "ci_gate"),
        # The answered gate's own stage raised: its checkpoint is still parked on the gate.
        (OLD_GATE, "waiting_for_approval", OLD_GATE),
    ],
)
async def test_a_supervised_run_that_raises_is_left_where_its_checkpoint_is(runner, monkeypatch, checkpoint, status, stage):
    from app.server import runner as runner_module

    record = _a_run(runner, auto_approve=False)
    record.pending_decision_payload = {"type": "approval", "decision": approve_write_decision()}

    def raised():
        runner.run_store.record_stage("run-row", "ci_gate", "Running the checks.", _now())
        raise RuntimeError("the stage broke")

    monkeypatch.setattr(runner_module, "build_workflow_graph", lambda **kw: _Graph(checkpoint, raised))

    await runner._run_loop(record, document=None, repository=None, resume=True)

    stored = runner.run_store.load("run-row")
    assert (stored.status, stored.current_stage) == (status, stage)


def test_a_stage_that_calls_no_model_names_itself_on_the_row(run_store, tmp_path):
    """The security review's fan-out resume returns at once, before any model call; its start is still on the row."""
    from langgraph.checkpoint.memory import MemorySaver

    from app.graph.workflow import build_workflow_graph
    from app.server.runner import RunRecord

    run_store.save(RunRecord(
        run_id="run-row", thread_id="thread-row", document_names=[], document_paths=[],
        status="running", current_stage=OLD_GATE,
    ))
    graph = build_workflow_graph(checkpointer=MemorySaver(), repo_root=str(tmp_path))

    graph.nodes["security_review"].bound.invoke(
        {"reviews_in_flight": ["security"]},
        {"configurable": {"thread_id": "thread-row", "app_run_id": "run-row"}},
    )

    stored = run_store.load("run-row")
    assert stored.current_stage == "security_review"
    assert "security" in stored.stage_meaning.lower()


def test_every_stage_the_graph_names_has_a_meaning():
    from langgraph.checkpoint.memory import MemorySaver

    from app.graph.workflow import build_workflow_graph
    from app.server.runner import stage_meaning_shown

    no_row = SimpleNamespace(current_stage="", stage_meaning=None)
    stages = [
        name for name in build_workflow_graph(model="fake-model", checkpointer=MemorySaver()).nodes
        if not name.startswith(("__", "user_review_")) and not name.endswith(("_worker", "_gather"))
        and name not in ("complete", "failed")
    ]

    assert [name for name in stages if stage_meaning_shown(no_row, name) == name] == []


def test_the_run_page_shows_the_row_when_it_is_newer_than_the_last_event():
    """A test round calls no model and publishes no event; the row named it after the last specialist's event."""
    from app.server.runs import _derive_stages, _stage_in_flight

    event_at = datetime(2026, 9, 15, 10, 0, tzinfo=timezone.utc)
    stages = _derive_stages([SimpleNamespace(
        event_type="tool_call", stage="specialist_testing_2", message=None, timestamp=event_at.isoformat(), metadata={},
    )], None)
    record = SimpleNamespace(
        status="running", current_stage="test_and_triage", updated_at=(event_at + timedelta(minutes=3)).isoformat(),
    )

    assert _stage_in_flight(record, stages, event_at.isoformat()) == "test_and_triage"


def test_reconcile_leaves_a_paused_unattended_run_paused(runner):
    from app.server import manage

    _a_run(runner, status="paused")

    manage.reconcile_runs()

    assert runner.run_store.load("run-row").status == "paused"
