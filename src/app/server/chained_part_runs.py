"""The next part of a brief built in parts, started when the part before it can be built on (`graph.chained_parts`,
behind `MEDIUM_BRIEF_AS_CHAINED_PARTS`).

`chained_parts.next_part(plan)` says what the next part's run is: its brief, its name and a start body that seeds it
from the previous part's run. Nothing sent it, so a chain stopped after its first part whatever that part's ending.
`start_the_next_part` is called at a run's end (`WorkflowRunner._handle_state`, after the part's ending is settled)
and starts that run by the API's own steps, without the HTTP layer: the part's brief stored as the run's document,
the run registered under its previous part's owner and tenant with that run's settings (review policy and reviewer,
auto-approve, delivery mode, frontier model or not, gate timeout, model overrides and pin, per-run switch settings, and
the confirmation its person gave the whole brief, so a part whose plan grows past the envelope has its budget scaled by
that plan rather than being stopped to ask again),
its workspace allocated and seeded from the previous part's product as a change request is
(`server.change_request_runs`), the plan carried into it (`chained_parts.started`), and the run started
(`WorkflowRunner.start_run`).

A part that failed is started once more the same way (LF.2593), from the product of the part before it, or from nothing
when it is the first. One whose run failed without an ending of its own - its worker was killed, a stage raised - is
settled by the sweep, when it has stayed failed for `LEFT_FAILED_SECONDS`: recovery or a person may resume it first.

Started once: the next part's run id is derived from the previous part's run and the part's number, so a repeated
end, a restarted worker or the sweep finds the run already there and starts nothing. With every run slot taken
(`MAX_CONCURRENT_RUNS`) the part is registered and waits, `created`, as a start refused for a full queue is left;
the worker's recurring sweep (`start_the_parts_waiting`) starts it when a slot is free. The sweep reads the switch as
each part's run has it, so a chain started with the switch on for its own run only (`loop.sh start` with
`SWITCHES_ON`) is swept as one started with it on for the deployment. Never raises: the previous run's ending stands
whatever happens here.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from app.observability.degraded import degraded

logger = logging.getLogger(__name__)

#: How many of the newest runs the sweep looks through for a part whose chain waits to be carried on.
SWEPT_RUNS = 100
#: What the transcript of the previous part says, under `chained_parts.RECORD_KIND`.
STARTED = "next part started"
STARTED_AGAIN = "part started again"
#: How long a part's run must have stood failed before the sweep takes it as ended, and when each was first seen so.
LEFT_FAILED_SECONDS = 30 * 60
_SEEN_FAILED: dict[str, float] = {}
WAITING = "next part waits for a run slot"
NOT_STARTED = "next part not started"


def run_id_of(previous_run_id: str, part: int) -> str:
    """The run id of part `part` (from 1) started from run `previous_run_id`: the same every time it is asked. Pure."""
    return f"run-{uuid.uuid5(uuid.NAMESPACE_URL, f'chained-part:{previous_run_id}:{part}')}"


def _thread_id_of(run_id: str) -> str:
    return f"thread-{uuid.uuid5(uuid.NAMESPACE_URL, f'chained-part-thread:{run_id}')}"


def _note(run_id: str, said: str, **fields: Any) -> None:
    try:
        from app.graph.chained_parts import RECORD_KIND
        from app.observability.transcript import record

        record(run_id, "", RECORD_KIND, event=said, **fields)
    except Exception as error:  # noqa: BLE001 - the start stands without its record
        degraded("record.chained_part_runs", error)


def _upload_dir(previous: Any) -> Path:
    """Where the run's document is kept: the deployment's upload folder, else beside the previous run's document."""
    configured = os.environ.get("WORKFLOW_UPLOAD_DIR", "").strip()
    if configured:
        return Path(configured)
    paths = list(getattr(previous, "document_paths", None) or [])
    if paths:
        return Path(paths[0]).parent
    from app.server.workspaces import workspace_root

    return workspace_root().parent / "uploads"


def _store_the_brief(previous: Any, following: dict[str, Any]) -> tuple[str, str]:
    """Keep the part's brief as an uploaded document: (its name, its stored path)."""
    from app.server.object_store import archive_file
    from app.server.uploads import ensure_upload_dir, validate_and_store

    title = re.sub(r"[^a-z0-9]+", "-", str(following.get("name") or "part").lower()).strip("-")[:60] or "part"
    name = f"{title}.md"
    folder = ensure_upload_dir(_upload_dir(previous))
    stored = validate_and_store(io.BytesIO(str(following.get("brief") or "").encode("utf-8")), name, folder)
    archive_file(f"uploads/{Path(stored.stored_path).name}", stored.stored_path)
    return stored.original_name, stored.stored_path


def _a_slot_is_free(runner: Any, run_id: str) -> bool:
    from app.server.runner import _max_concurrent_runs

    limit = _max_concurrent_runs()
    if limit <= 0:
        return True
    try:
        return runner.run_store.count_in_flight(excluding=run_id) < limit
    except Exception:  # noqa: BLE001 - the start's own dispatch counts again
        return True


def _prepared(workspace: Path, run_id: str) -> bool:
    """Whether the part's workspace is seeded already: its plan names this run."""
    from app.graph import chained_parts

    return chained_parts.part_of(chained_parts.read(workspace), run_id) is not None


def _prepare(runner: Any, previous: Any, following: dict[str, Any], run_id: str, tenant_id: str) -> Path:
    """The part's workspace, seeded from the previous part's product with the plan carried in, as the API's start
    prepares a seeded run. Raises on a failure, for the caller to record."""
    from app.graph import carried_tests, chained_parts, terminal_state
    from app.models.model_pin import as_the_run
    from app.server import repository_delivery
    from app.server.models import StartRunRequest
    from app.server.seeding import seed_workspace
    from app.server.workspaces import allocate_workspace
    from app.tools.version_control import initialise_repository

    workspace = allocate_workspace(run_id, None, tenant_id)
    if _prepared(workspace, run_id):
        return workspace
    source = StartRunRequest(**following["start"]).source
    part = int(following["part"]) - 1

    def a_completed_run_s_workspace(finished_id: str) -> Path | None:
        found = runner.run_store.load(finished_id)
        if found is None or found.status != "completed" or not found.repo_root or found.tenant_id != tenant_id:
            return None
        return Path(found.repo_root)

    # Seeded as the previous run's switches have it: a change request is a switch of its own.
    with as_the_run(previous.run_id):
        seed_workspace(workspace, source, resolve_upload=lambda _: None, resolve_run=a_completed_run_s_workspace)
    # What the previous run said of its own product at its end is not this product's.
    for name in (terminal_state.MARKER, terminal_state.NOTES, terminal_state.EVERY_NOTE):
        (workspace / name).unlink(missing_ok=True)
    initialise_repository(workspace)
    if part:
        carried_tests.contest(workspace, following["plan"]["parts"][part - 1].get("open") or [])
    repository_delivery.remember(run_id, workspace, source)
    # After seeding: seeding leaves the previous run's `.harness` behind. Last, so a workspace whose plan names the
    # run is one prepared in full.
    chained_parts.started(workspace, following["plan"], int(following["part"]), run_id)
    return workspace


async def start_the_next_part(runner: Any, previous: Any) -> str | None:
    """Start the run that carries the chain on after run `previous`: the next part's, when every part before it can be
    built on, or its own part's again when it failed (`chained_parts.next_part`); the part's run id when it is started or waits for a slot, else None. Never raises."""
    try:
        return await _start_the_next_part(runner, previous)
    except Exception as error:  # noqa: BLE001 - the previous run's ending stands
        degraded("chained_part_runs.start", error)
        _note(getattr(previous, "run_id", ""), NOT_STARTED, why=f"{type(error).__name__}: {str(error)[:200]}")
        return None


async def _start_the_next_part(runner: Any, previous: Any) -> str | None:
    from app.graph import chained_parts
    from app.models.model_pin import as_the_run
    from app.server import change_request_runs

    if getattr(previous, "status", "") not in ("completed", "failed") or not getattr(previous, "repo_root", None):
        return None
    with as_the_run(previous.run_id):
        if not chained_parts.enabled():
            return None
        seeding_on = change_request_runs.enabled()
    plan = await asyncio.to_thread(chained_parts.read, previous.repo_root)
    following = chained_parts.next_part(plan)
    if following is None:
        return None
    run_id = run_id_of(previous.run_id, int(following["part"]))
    existing = await asyncio.to_thread(runner.run_store.load, run_id)
    again = bool(following["again"])
    if existing is not None and existing.status != "created":
        if again:
            await asyncio.to_thread(chained_parts.retried, previous.repo_root, previous.run_id, run_id)
        return run_id
    which = f"part {following['part']} of {following['of']}" + (", again" if again else "")
    if not seeding_on:
        _note(previous.run_id, NOT_STARTED, part=following["part"],
              why="a later part starts from the previous part's product, and runs seeded from a run are switched "
                  "off (CHANGE_REQUEST_RUNS)")
        return None
    # Measured as the cut measured it: what the part adds, without the structure the whole brief has (LF.2447).
    past = await asyncio.to_thread(chained_parts.past_the_envelope, plan, int(following["part"]) - 1)
    if past:
        _note(previous.run_id, NOT_STARTED, part=following["part"],
              why=f"the part's brief is past the measured envelope on its own: {past}")
        return None

    tenant_id = previous.tenant_id
    if existing is None:
        names, paths = await asyncio.to_thread(_store_the_brief, previous, following)
        runner.register_run(
            run_id=run_id, thread_id=_thread_id_of(run_id), document_names=[names], document_paths=[paths],
            owner=previous.owner, tenant_id=tenant_id, review_policy=previous.review_policy,
            reviewer=previous.reviewer, auto_approve=previous.auto_approve, model_overrides=previous.model_overrides,
        )
        store = runner.run_store
        await asyncio.to_thread(store.set_run_name, run_id, str(following.get("name") or "")[:80] or None)
        switches = await asyncio.to_thread(store.switch_overrides, previous.run_id)
        if switches:
            await asyncio.to_thread(store.set_switch_overrides, run_id, switches)
        # The person confirmed the whole brief, past the envelope: every part of it runs on that confirmation.
        confirmed = await asyncio.to_thread(store.fit_confirmation, previous.run_id)
        if confirmed:
            await asyncio.to_thread(store.set_fit_confirmation, run_id, confirmed)
        from app.server.auth import record_audit

        await asyncio.to_thread(lambda: record_audit(
            actor=previous.owner, tenant_id=tenant_id, action="run.create", subject=run_id,
            detail={"documents": [names], "chained_from": previous.run_id, "part": which,
                    "started_by": "the harness, when " + ("its first attempt failed" if again else
                                                          "the part before it could be built on")}))
        existing = await asyncio.to_thread(runner.run_store.load, run_id)

    if not _a_slot_is_free(runner, run_id):
        _note(previous.run_id, WAITING, part=following["part"], run=run_id)
        return run_id

    workspace = await asyncio.to_thread(_prepare, runner, previous, following, run_id, tenant_id)

    from app.documents import read_document
    from app.server.runner import RunConflict
    from app.tools.repository import build_repository_context

    document = await asyncio.to_thread(read_document, list(existing.document_paths))
    repository = await asyncio.to_thread(build_repository_context, str(workspace), allow_subdirectories=True)
    pinned, last = (await asyncio.to_thread(runner.run_store.model_state, previous.run_id)) or (False, {})
    try:
        await runner.start_run(
            run_id, document, repository,
            review_policy=existing.review_policy, reviewer=existing.reviewer or previous.reviewer,
            auto_approve=existing.auto_approve, model_overrides=dict(previous.model_overrides or {}),
            delivery_mode=previous.delivery_mode or None,
            use_frontier_model=False if previous.local_only else None,
            approval_timeout_minutes=previous.approval_timeout_minutes,
            pin_model=bool(pinned),
            pin_base_url=(last.get("OPENAI_BASE_URL") or None) if pinned else None,
            pin_model_name=(last.get("OPENAI_MODEL") or None) if pinned else None,
        )
    except RunConflict as error:
        # Every slot taken (or a start already won): left `created`, the sweep starts it when a slot is free.
        _note(previous.run_id, WAITING, part=following["part"], run=run_id, why=str(error)[:200])
        return run_id
    if again:
        await asyncio.to_thread(chained_parts.retried, previous.repo_root, previous.run_id, run_id)
    _note(previous.run_id, STARTED_AGAIN if again else STARTED, part=following["part"], run=run_id)
    logger.info("Run %s: %s started as run %s", previous.run_id, which, run_id)
    return run_id


def _settled_by_the_sweep(record: Any, now: float) -> None:
    """Record the ending of a part whose run failed without one - its worker killed, a stage raised - once it has stood
    failed for `LEFT_FAILED_SECONDS`, so it is built once more. Only a plan that says its parts may be (`retries`), and
    never a run that was asked to stop."""
    from app.graph import chained_parts

    plan = chained_parts.read(record.repo_root)
    index = chained_parts.part_of(plan, record.run_id)
    if (plan is None or index is None or not plan.get("retries") or plan["parts"][index].get("outcome")
            or getattr(record, "cancel_requested", False)):
        return
    if now - _SEEN_FAILED.setdefault(record.run_id, now) < LEFT_FAILED_SECONDS:
        return
    chained_parts.settle(record.repo_root, record.run_id, delivered=False, released=False,
                         why=str(record.error or "its run stopped and no reason was recorded"))


async def start_the_parts_waiting(runner: Any, *, newest: int = SWEPT_RUNS,
                                  clock: Callable[[], float] = time.monotonic) -> int:
    """Start every part its chain waits for and that is not running yet (one that waited for a slot, one a stopped
    worker never started, or one to be built again); how many ended parts among the newest runs have the run that
    carries their chain on (started now, waiting, or already running). Never raises. Nothing for a run whose own switch setting,
    or the deployment's, is off (`start_the_next_part` reads it as that run has it)."""
    try:
        records = await asyncio.to_thread(runner.run_store.list_all, limit=newest)
    except Exception as error:  # noqa: BLE001 - the sweep goes on without it
        degraded("chained_part_runs.sweep", error)
        return 0
    started = 0
    for record in records:
        if getattr(record, "status", "") != "failed":
            _SEEN_FAILED.pop(getattr(record, "run_id", ""), None)
        if getattr(record, "status", "") not in ("completed", "failed") or not getattr(record, "repo_root", None):
            continue
        from app.graph import chained_parts

        if not Path(record.repo_root, chained_parts.PLAN_FILE).is_file():
            continue
        if record.status == "failed":
            await asyncio.to_thread(_settled_by_the_sweep, record, clock())
        if await start_the_next_part(runner, record):
            started += 1
    return started


__all__ = ["LEFT_FAILED_SECONDS", "NOT_STARTED", "STARTED", "STARTED_AGAIN", "SWEPT_RUNS", "WAITING", "run_id_of", "start_the_next_part",
           "start_the_parts_waiting"]
