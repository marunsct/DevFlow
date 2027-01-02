"""A brief built in parts, started with the chained-parts switch on for its own run only, cuts, seeds and starts each
part on the last as a chain started with it on for the deployment does (combined plan 2026-12-22, item 8).

`loop.sh start` and `loop.sh bench` turn a switch on for one run (`SWITCHES_ON`, the run's own settings), which is how
a trial arm is started on a frozen deployment. Found when the lane was wired: the worker's sweep, which starts a part
that waited for a run slot, read the switch as the deployment has it, so such a part waited for ever; and the next
part's run did not carry the confirmation its person gave the whole brief, so a part whose plan grew past the envelope
stopped to ask again. The model is stubbed: the cut is its one reply.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from app import switches
from app.acceptance import suite
from app.acceptance.criteria import number
from app.documents import DocumentContent, read_document
from app.graph import chained_parts, run_fit
from app.models.model_pin import as_the_run
from chained_briefs import BRIEF, PAGE, RECORDS, answering, never_asked, reply

SWITCH = "MEDIUM_BRIEF_AS_CHAINED_PARTS"
CONFIRMED = {"by": "alice", "at": "2026-12-22T00:00:00+00:00", "verdict": "red", "reasons": ["past the envelope"],
             "budget_minutes": 480}


@pytest.fixture(autouse=True)
def a_deployment(monkeypatch, tmp_path):
    """A measured model, this test's own folders, runs seeded from runs allowed, the chain off for the deployment and
    each run's own switch settings read."""
    monkeypatch.setattr("app.stacks.support_matrix.the_model_and_its_tier", lambda: ("a-model", "standard"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("WORKFLOW_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    monkeypatch.setenv("WORKFLOW_UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("CHANGE_REQUEST_RUNS", "on")
    monkeypatch.setenv(SWITCH, "off")
    monkeypatch.setenv("SWITCH_OVERRIDES_FROM_SETTINGS", "on")
    monkeypatch.delenv("MAX_CONCURRENT_RUNS", raising=False)
    switches._RUN_OVERRIDES.clear()
    yield
    switches._RUN_OVERRIDES.clear()


@pytest.fixture
def dispatched(monkeypatch):
    """The runs handed to a worker: the broker is the edge, so its hand-offs are recorded here."""
    import app.server.tasks as tasks_module

    handed: list[dict] = []

    def delay(**kwargs):
        handed.append(kwargs)
        return SimpleNamespace(id=f"task-{len(handed)}")

    monkeypatch.setattr(tasks_module.execute_workflow_run, "delay", delay)
    return handed


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.events import EventBus
    from app.server.redis_client import reset_clients
    from app.server.runner import WorkflowRunner

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    return WorkflowRunner(EventBus(), run_store=run_store)


def _started_with_its_own_switch(runner, tmp_path: Path, run_id: str = "run-chain-a"):
    """A red brief's run started on its person's confirmation with the switch on for it alone, through its intake:
    the stubbed model cuts the brief, and the run builds the first part, a product with a green test."""
    root = tmp_path / "first"
    (root / "records").mkdir(parents=True)
    (root / "records" / "test_records.py").write_text("def test_a_record_is_kept():\n    assert True\n")
    brief = tmp_path / "brief.md"
    brief.write_text(BRIEF)
    record = runner.register_run(run_id=run_id, thread_id=f"thread-{run_id}", document_names=["brief.md"],
                                 document_paths=[str(brief)], owner="alice", tenant_id="acme", auto_approve=True)
    record.status, record.repo_root = "running", str(root)
    runner.run_store.save(record)
    runner.run_store.set_switch_overrides(run_id, {SWITCH: True})
    runner.run_store.set_fit_confirmation(run_id, CONFIRMED)
    document = DocumentContent(source_path="brief.md", source_type="markdown", text=BRIEF, truncated=False)
    state = {"document": document, "repository": SimpleNamespace(root_path=str(root)),
             "fit": {**run_fit.at_the_start(BRIEF), "confirmed": CONFIRMED}, "stage": "product_manager"}
    with as_the_run(run_id):
        update = chained_parts.at_intake(state, None, run_id=run_id, root=root, ask=answering(reply()))
    return record, update


async def _released(runner, record) -> None:
    await runner._handle_state(record, SimpleNamespace(invoke=lambda *_: None),
                               {"stage": "complete", "completion_gaps": [], "error": None}, {})


def _the_next(runner, *known: str):
    return [found for found in runner.run_store.list_all(limit=20) if found.run_id not in known]


async def test_a_red_brief_is_cut_and_its_delivered_first_part_seeds_the_next_part_on_the_run_s_own_switch(
        runner, tmp_path, dispatched):
    record, update = _started_with_its_own_switch(runner, tmp_path)

    assert RECORDS in update["document"].text and PAGE not in update["document"].text
    assert update["fit"]["verdict"] == "green" and update["fit"]["confirmed"] == CONFIRMED

    await _released(runner, record)

    [following] = _the_next(runner, record.run_id)
    assert following.status == "running" and [h["run_id"] for h in dispatched] == [following.run_id]
    workspace = Path(following.repo_root)
    assert (workspace / "records" / "test_records.py").is_file()
    assert runner.run_store.switch_overrides(following.run_id) == {SWITCH: True}
    assert runner.run_store.fit_confirmation(following.run_id) == CONFIRMED
    text = read_document(following.document_paths).text
    on_its_part = {"document": DocumentContent(source_path="b.md", source_type="markdown", text=text,
                                               truncated=False),
                   "repository": SimpleNamespace(root_path=str(workspace))}
    with as_the_run(following.run_id):
        again = chained_parts.at_intake(on_its_part, None, run_id=following.run_id, root=workspace, ask=never_asked)
    assert again["chained_parts"]["this_part"] == 1


async def test_the_next_part_runs_on_the_whole_brief_s_confirmation_so_a_longer_plan_scales_its_budget(
        runner, tmp_path, dispatched):
    from app.agents.scrum_master import SprintDefinition, SprintPlanOutput

    record, _ = _started_with_its_own_switch(runner, tmp_path)
    await _released(runner, record)
    [following] = _the_next(runner, record.run_id)
    document = read_document(following.document_paths)

    fit = await runner._say_how_the_brief_fits(following, document)
    plan = SprintPlanOutput(sprints=[SprintDefinition(goal=f"S{n}", user_value="v", criteria=[]) for n in range(5)])
    state = {"document": document, "fit": fit, "sprint_plan": plan}

    assert fit["verdict"] == "green" and fit["confirmed"] == CONFIRMED
    assert run_fit.unconfirmed_after_the_plan(state) is None
    assert run_fit.of_the_run(state)["budget_minutes"] == 600


async def test_a_first_part_released_with_a_criterion_its_interface_names_deferred_is_built_again_from_nothing(
        runner, tmp_path, dispatched):
    record, _ = _started_with_its_own_switch(runner, tmp_path)
    sign_in = next(criterion.id for criterion in number(RECORDS) if "/signin" in criterion.text)
    suite.save_criteria(record.repo_root, number(RECORDS), {sign_in: "could not be made to pass"})

    await _released(runner, record)

    assert chained_parts.read(record.repo_root)["parts"][0]["outcome"] == chained_parts.PARTIAL
    [again] = _the_next(runner, record.run_id)
    assert [part["run_id"] for part in chained_parts.read(again.repo_root)["parts"]] == [again.run_id, ""]
    assert not (Path(again.repo_root) / ".harness" / "seeded.json").exists(), "its product seeds no run"


async def test_a_part_that_waited_for_a_slot_is_started_by_the_sweep_on_the_run_s_own_switch(
        runner, tmp_path, dispatched, monkeypatch):
    from app.server.chained_part_runs import start_the_parts_waiting

    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "1")
    busy = runner.register_run(run_id="run-chain-busy", thread_id="thread-busy", document_names=["b.md"],
                               document_paths=["/tmp/b.md"], owner="bob", tenant_id="acme")
    busy.status = "running"
    runner.run_store.save(busy)
    record, _ = _started_with_its_own_switch(runner, tmp_path)
    await _released(runner, record)
    [waiting] = _the_next(runner, record.run_id, busy.run_id)
    assert waiting.status == "created" and dispatched == []

    busy.status = "completed"
    runner.run_store.save(busy)
    await start_the_parts_waiting(runner)

    assert runner.run_store.load(waiting.run_id).status == "running"
    assert [handed["run_id"] for handed in dispatched] == [waiting.run_id]
