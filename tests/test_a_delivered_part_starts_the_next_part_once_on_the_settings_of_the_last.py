"""A delivered part of a brief built in parts starts the next part's run, once, on the last part's settings (LF.2127;
behind `MEDIUM_BRIEF_AS_CHAINED_PARTS`, review 2026-12-09 item 7).

Found when the chain was built: a part's ending was recorded and the next part's start request was built, but nothing
sent it, so a brief cut into parts stopped after its first part whatever that part's ending. Now the run's end starts
the next part's run seeded from the delivered product, named after its part, with the person's settings; a repeated
end starts nothing more; with every run slot taken the part waits and the worker's sweep starts it when one is free;
a failure to start it never fails the ending; and with the switch off nothing changes.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.graph import chained_parts
from chained_briefs import BRIEF, FREEZES, PAGE, RECORDS, answering, reply

PINNED_TO = {"OPENAI_BASE_URL": "http://models.example:9000/v1", "OPENAI_MODEL": "a-pinned-model"}


@pytest.fixture(autouse=True)
def a_deployment(monkeypatch, tmp_path):
    """A measured model, this test's own transcripts, workspaces and uploads, and runs seeded from runs allowed."""
    monkeypatch.setattr("app.stacks.support_matrix.the_model_and_its_tier", lambda: ("a-model", "standard"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("WORKFLOW_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    monkeypatch.setenv("WORKFLOW_UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("CHANGE_REQUEST_RUNS", "on")
    monkeypatch.delenv("MAX_CONCURRENT_RUNS", raising=False)


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setenv("MEDIUM_BRIEF_AS_CHAINED_PARTS", "on")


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


def _state(root: Path):
    from app.documents import DocumentContent
    from app.graph import run_fit

    document = DocumentContent(source_path="brief.md", source_type="markdown", text=BRIEF, truncated=False)
    return {"document": document, "repository": SimpleNamespace(root_path=str(root)),
            "fit": run_fit.at_the_start(BRIEF), "stage": "product_manager"}


def _part_one(runner, tmp_path: Path, *, cut: bool = True, name: str = "", answer: str = ""):
    """Run "run-a" building the first part: a product with a green test, the plan of the parts, the person's
    settings (unattended, thorough, the build model only, a gate timeout, a pinned model, a switch of its own)."""
    root = tmp_path / "first"
    (root / "records").mkdir(parents=True)
    (root / "records" / "test_records.py").write_text("def test_a_record_is_kept():\n    assert True\n")
    brief = tmp_path / "brief.md"
    brief.write_text(BRIEF)
    record = runner.register_run(run_id="run-a", thread_id="thread-a", document_names=["brief.md"],
                                 document_paths=[str(brief)], owner="alice", tenant_id="acme", reviewer="alice",
                                 auto_approve=True)
    record.status, record.repo_root = "running", str(root)
    record.delivery_mode, record.local_only, record.approval_timeout_minutes = "thorough", True, 45
    runner.run_store.save(record)
    runner.run_store.set_model_pin("run-a", True, last=PINNED_TO)
    runner.run_store.set_switch_overrides("run-a", {"REGRESSION_CONTRACT": True})
    if name:
        runner.run_store.set_run_name("run-a", name)
    if cut:
        chained_parts.at_intake(_state(root), None, run_id="run-a", root=root, ask=answering(answer or reply()))
    else:  # the plan a cut made while the switch was on
        chained_parts.write(root, chained_parts.plan_of(tuple(chained_parts.parts_in(reply())), run_id="run-a"))
    return record


async def _ended(runner, record, stage: str = "complete", gaps: list[str] | None = None) -> None:
    await runner._handle_state(record, SimpleNamespace(invoke=lambda *_: None),
                               {"stage": stage, "completion_gaps": gaps or [],
                                "error": None if stage == "complete" else "The escalation limit was reached."}, {})


def _other_runs(runner, *known: str):
    return [found for found in runner.run_store.list_all(limit=20) if found.run_id not in {"run-a", *known}]


async def test_a_delivered_part_starts_the_next_part_from_its_product_on_its_settings(
        runner, tmp_path, switched_on, dispatched):
    from app.documents import read_document

    record = _part_one(runner, tmp_path)

    await _ended(runner, record)

    [following] = _other_runs(runner)
    assert following.status == "running"
    assert [(handed["run_id"], handed["resume"]) for handed in dispatched] == [(following.run_id, False)]
    assert runner.run_store.run_names([following.run_id]) == {following.run_id: "Records page (part 2 of 2)"}
    text = read_document(following.document_paths).text
    assert PAGE.splitlines()[0] in text and FREEZES in text
    workspace = Path(following.repo_root)
    assert (workspace / "records" / "test_records.py").is_file()
    assert [part["run_id"] for part in chained_parts.read(workspace)["parts"]] == ["run-a", following.run_id]
    assert (following.owner, following.tenant_id, following.reviewer, following.auto_approve) == (
        "alice", "acme", "alice", True)
    assert (following.delivery_mode, following.local_only, following.approval_timeout_minutes) == (
        "thorough", True, 45)
    pinned, last = runner.run_store.model_state(following.run_id)
    assert pinned and (last["OPENAI_BASE_URL"], last["OPENAI_MODEL"]) == (
        "http://models.example:9000/v1", "a-pinned-model")
    assert runner.run_store.switch_overrides(following.run_id) == {"REGRESSION_CONTRACT": True}


async def test_a_part_handed_an_interface_of_many_routes_starts_as_the_cut_measured_it(
        runner, tmp_path, switched_on, dispatched):
    """LF.2447: the next part was measured on its run's brief, the interface it is handed included, so a part handed
    13 routes by the service before it was red (its routes, and the page with the brief's own service and accounts)
    and never started after a cut that held. It is measured as the cut measured it: what it adds."""
    handed = ("the service's POST /signup, POST /signin, POST /signout, POST /refresh, GET /me, GET /records, "
              "POST /records, GET /records/{id}, PUT /records/{id}, PATCH /records/{id}, DELETE /records/{id}, "
              "GET /health and GET /openapi.json, as the interface states them")
    record = _part_one(runner, tmp_path, answer=reply([{"title": "Records", "text": RECORDS, "freezes": handed},
                                                       {"title": "Records page", "text": PAGE, "freezes": ""}]))

    await _ended(runner, record)

    [following] = _other_runs(runner)
    assert following.status == "running" and [entry["run_id"] for entry in dispatched] == [following.run_id]


async def test_an_ending_written_again_or_swept_starts_the_next_part_only_once(
        runner, tmp_path, switched_on, dispatched):
    from app.server.chained_part_runs import start_the_parts_waiting

    record = _part_one(runner, tmp_path)
    await _ended(runner, record)

    await _ended(runner, record)
    await start_the_parts_waiting(runner)

    assert len(_other_runs(runner)) == 1 and len(dispatched) == 1


@pytest.mark.parametrize("stage, gaps", [
    ("failed", []),
    ("complete", ["No acceptance suite was locked; the milestone reviews were the only gate."]),
], ids=["failed", "released with a gap that may mean breakage"])
async def test_a_part_that_cannot_be_built_on_is_built_once_more_and_the_next_part_is_not_started(runner, tmp_path, switched_on, dispatched, stage, gaps):
    record = _part_one(runner, tmp_path)

    await _ended(runner, record, stage, gaps)

    [again] = _other_runs(runner)
    assert [handed["run_id"] for handed in dispatched] == [again.run_id]
    assert chained_parts.read(again.repo_root)["parts"][0]["run_id"] == again.run_id, "part 1 again, not part 2"


async def test_with_the_switch_off_a_delivered_part_starts_nothing(runner, tmp_path, dispatched):
    from app.server.chained_part_runs import start_the_parts_waiting

    record = _part_one(runner, tmp_path, cut=False)

    await _ended(runner, record)
    swept = await start_the_parts_waiting(runner)

    assert _other_runs(runner) == [] and dispatched == [] and swept == 0
    assert runner.run_store.load("run-a").status == "completed"


async def test_with_every_run_slot_taken_the_next_part_waits_and_the_sweep_starts_it_when_one_is_free(
        runner, tmp_path, switched_on, dispatched, monkeypatch):
    from app.server.chained_part_runs import start_the_parts_waiting

    monkeypatch.setenv("MAX_CONCURRENT_RUNS", "1")
    busy = runner.register_run(run_id="run-other", thread_id="thread-other", document_names=["b.md"],
                               document_paths=["/tmp/b.md"], owner="bob", tenant_id="acme")
    busy.status = "running"
    runner.run_store.save(busy)
    record = _part_one(runner, tmp_path)

    await _ended(runner, record)
    [waiting] = _other_runs(runner, "run-other")
    assert waiting.status == "created" and dispatched == []

    busy.status = "completed"
    runner.run_store.save(busy)
    await start_the_parts_waiting(runner)

    assert runner.run_store.load(waiting.run_id).status == "running"
    assert [handed["run_id"] for handed in dispatched] == [waiting.run_id]


async def test_a_next_part_that_cannot_be_prepared_never_fails_the_ending(
        runner, tmp_path, switched_on, dispatched, monkeypatch):
    blocked = tmp_path / "not-a-folder"
    blocked.write_text("")
    monkeypatch.setenv("WORKFLOW_WORKSPACE_ROOT", str(blocked))
    record = _part_one(runner, tmp_path)

    await _ended(runner, record)

    assert runner.run_store.load("run-a").status == "completed"
    assert chained_parts.read(tmp_path / "first")["parts"][0]["outcome"] == "delivered"
    assert [waiting.status for waiting in _other_runs(runner)] == ["created"] and dispatched == []


async def test_without_runs_seeded_from_runs_the_next_part_is_not_started(
        runner, tmp_path, switched_on, dispatched, monkeypatch):
    monkeypatch.setenv("CHANGE_REQUEST_RUNS", "off")
    record = _part_one(runner, tmp_path)

    await _ended(runner, record)

    assert _other_runs(runner) == [] and dispatched == []


def test_the_run_that_cuts_the_brief_is_named_after_its_first_part(runner, tmp_path, switched_on):
    _part_one(runner, tmp_path)

    assert runner.run_store.run_names(["run-a"]) == {"run-a": "Records (part 1 of 2)"}


def test_a_name_the_person_gave_the_run_is_kept_when_the_brief_is_cut(runner, tmp_path, switched_on):
    _part_one(runner, tmp_path, name="My records")

    assert runner.run_store.run_names(["run-a"]) == {"run-a": "My records"}


def test_a_long_title_keeps_its_part_number_in_the_name():
    plan = {"parts": [{"title": "A" * 200}, {"title": "B"}]}

    assert chained_parts.name_of(plan, 0).endswith(" (part 1 of 2)") and len(chained_parts.name_of(plan, 0)) == 80
