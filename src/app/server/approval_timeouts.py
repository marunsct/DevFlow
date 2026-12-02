"""A gate that asks a person approves itself once the run's timeout has passed.

A run is either attended - every approval and review waits for a person, however
long - or unattended (`auto_approve`), with no checkpoint at all. A run started
with `approval_timeout_minutes` sits between: a person can approve the
specification or the sprint when they are there, and when nobody answers in
that time the run goes on as an unattended one would.

Every gate has a deadline (launch plan L5): the run's own timeout, the plan gate's default, else
`GATE_DEADLINE_MINUTES` (60). Measured: an escalation waited 9.5 hours twice with nobody told. At the deadline a gate
the run may answer itself is approved as before; a gate only a person may decide - no timeout of its own, or
thorough delivery's gating findings - is parked instead: it stays waiting, holds no run slot, and its record says
"Waiting for decision expired"; an answer later resumes it from where it stopped, with nothing lost.

The API process sweeps once a minute. Several server processes may sweep at
once; `submit_approval` and `submit_review` move a run out of waiting with a
compare-and-set, so only one of them dispatches it and the rest are refused.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterable

logger = logging.getLogger(__name__)

SWEEP_SECONDS = 60
_WAITING = {"waiting_for_approval": "approval", "waiting_for_review": "review"}
#: Minutes a gate with no timeout of its own waits before its deadline; `GATE_DEADLINE_MINUTES` sets it.
DEFAULT_GATE_DEADLINE_MINUTES = 60
#: The start of the error a parked gate's record carries; answering the gate clears it.
EXPIRED_MARKER = "Waiting for decision expired:"


def _when(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def minutes_for(record: Any, kind: str | None) -> int | None:
    """How long this run's gate waits: the run's own timeout, else the plan gate's default; None waits for ever.

    The plan gate always has a time (plan WS.3): it is a go asked for before the build, not a review a run is
    meant to stop at, so a run left alone at it goes on by itself.
    """
    minutes = getattr(record, "approval_timeout_minutes", None)
    if minutes:
        return int(minutes)
    from app.graph.plan_gate import PLAN_GATE_STAGE, plan_gate_minutes

    if kind == "review" and str(getattr(record, "current_stage", "") or "") == PLAN_GATE_STAGE:
        return plan_gate_minutes()
    return None


def gate_deadline_minutes() -> int:
    """Minutes a gate with no timeout of its own waits: `GATE_DEADLINE_MINUTES`, else 60; never less than 1."""
    raw = os.environ.get("GATE_DEADLINE_MINUTES", "").strip()
    try:
        return max(1, int(raw)) if raw else DEFAULT_GATE_DEADLINE_MINUTES
    except ValueError:
        return DEFAULT_GATE_DEADLINE_MINUTES


def deadline_minutes(record: Any, kind: str | None) -> int:
    """How long this gate waits before its deadline: its own timeout when it has one, else the gate default."""
    return minutes_for(record, kind) or gate_deadline_minutes()


def deadline_of(record: Any) -> datetime | None:
    """When the run's waiting gate reaches its deadline, or None when nothing waits."""
    kind = _WAITING.get(str(getattr(record, "status", "") or ""))
    since = waiting_since(record)
    if not kind or since is None:
        return None
    return since + timedelta(minutes=deadline_minutes(record, kind))


def at_deadline(record: Any, read_state: Callable[[], dict] | None = None) -> str:
    """What happens at the waiting gate's deadline: "approve" (it answers itself), "park" (only a person may decide
    it), or "" when nothing waits. `read_state` reads the run's graph state, asked only for an escalation."""
    kind = _WAITING.get(str(getattr(record, "status", "") or ""))
    if not kind:
        return ""
    if not minutes_for(record, kind):
        return "park"
    if kind == "review" and _held_for_a_person(record, read_state):
        return "park"
    return "approve"


def is_parked(record: Any) -> bool:
    """Whether the run's gate passed its deadline and was parked for a person's decision."""
    return (str(getattr(record, "status", "") or "") in _WAITING
            and str(getattr(record, "error", "") or "").startswith(EXPIRED_MARKER))


def expired(records: Iterable[Any], now: datetime) -> list[tuple[str, str, int]]:
    """(run id, kind, minutes) for each gate with no timeout of its own past its deadline and not parked yet."""
    found = []
    for record in records:
        kind = _WAITING.get(str(getattr(record, "status", "") or ""))
        if not kind or minutes_for(record, kind) or is_parked(record):
            continue
        deadline = deadline_of(record)
        if deadline is not None and now >= deadline:
            found.append((record.run_id, kind, deadline_minutes(record, kind)))
    return found


def waiting_since(record: Any) -> datetime | None:
    """Since when the run's gate has waited: its record's last update, which the gate's opening wrote."""
    return _when(getattr(record, "updated_at", None))


def due(records: Iterable[Any], now: datetime) -> list[tuple[str, str, int]]:
    """(run id, "approval" or "review", minutes) for each run whose gate has waited past its timeout."""
    found = []
    for record in records:
        kind = _WAITING.get(str(getattr(record, "status", "") or ""))
        minutes = minutes_for(record, kind)
        since = waiting_since(record)
        if kind and minutes and since and now - since >= timedelta(minutes=int(minutes)):
            found.append((record.run_id, kind, int(minutes)))
    return found


async def approve_what_is_due(runner: Any, now: datetime | None = None) -> list[str]:
    """Approve every gate past its timeout, and park every gate only a person may decide once it is past its
    deadline; the run ids approved."""
    from app.agents.approval import approve_write_decision
    from app.graph.workflow import approve_decision

    now = now or datetime.now(timezone.utc)
    records = runner.run_store.list_all(limit=500, offset=0)
    stages = {record.run_id: str(getattr(record, "current_stage", "") or "") for record in records}
    approved = []
    held = {record.run_id: record for record in records}
    for run_id, kind, minutes in due(records, now):
        if is_parked(held.get(run_id)):
            continue
        if kind == "review" and _held_for_a_person(held.get(run_id)):
            await park(runner, held[run_id], kind, minutes)
            continue
        why = f"Approved automatically: nobody answered within {minutes} minute(s)."
        try:
            if kind == "approval":
                await runner.submit_approval(run_id, approve_write_decision())
            else:
                await runner.submit_review(run_id, approve_decision(comment=why, by_timeout=True))
        except Exception as error:  # noqa: BLE001 - another process won, or the run moved on
            logger.info("Did not approve %s after its timeout: %s", run_id, error)
            continue
        logger.warning("%s: %s", run_id, why)
        await _say_it_went_on_by_itself(runner, run_id, stages.get(run_id, ""), kind, minutes, why)
        approved.append(run_id)
    for run_id, kind, minutes in expired(records, now):
        await park(runner, held[run_id], kind, minutes)
    return approved


def parked_message(kind: str, minutes: int) -> str:
    """What a parked gate's record says: what expired, that nothing was lost, and how the run goes on."""
    return (f"{EXPIRED_MARKER} nobody decided this {kind} within {minutes} minute(s). The run is parked here and "
            "holds no run slot; nothing was lost. Open the run and give your decision, and it goes on from this "
            "point.")


async def park(runner: Any, record: Any, kind: str, minutes: int) -> bool:
    """Mark the gate as past its deadline, and tell the run's stream and the notification channels. Never raises.

    The run stays waiting, so an answer resumes it exactly as before; its waiting time (the record's update time,
    which the deadline is counted from) is kept as it was.
    """
    run_id, status = record.run_id, str(getattr(record, "status", "") or "")
    stage = str(getattr(record, "current_stage", "") or "")
    message = parked_message(kind, minutes)
    since = getattr(record, "updated_at", None)
    since_text = since.isoformat() if isinstance(since, datetime) else str(since or "")
    try:
        if not runner.run_store.compare_and_set_status(run_id, status, status, updated_at=since_text, error=message):
            return False
    except Exception:  # noqa: BLE001 - another process won, or the run moved on
        logger.info("Did not park %s at its gate deadline", run_id, exc_info=True)
        return False
    logger.warning("%s: %s", run_id, message)
    try:
        from app.observability.transcript import record as note

        note(run_id, stage, "gate", event="expired", gate=kind, minutes=minutes)
    except Exception:  # noqa: BLE001 - a record must never cost the run
        logger.debug("Could not record the gate's expiry", exc_info=True)
    bus = getattr(runner, "event_bus", None)
    if bus is not None:
        try:
            from app.server.events import RunEvent

            await bus.publish(run_id, RunEvent(
                run_id=run_id, sequence=await bus.next_sequence(run_id), stage=stage, event_type="log",
                message=message, metadata={"gate": kind, "gate_expired": True, "minutes": minutes},
            ))
        except Exception:  # noqa: BLE001 - an event that cannot be sent never stops the sweep
            logger.debug("Could not publish the gate's expiry", exc_info=True)
    from app.server import stall_notices

    stall_notices.notify([{"run_id": run_id, "kind": "gate expired", "stage": stage, "minutes": minutes,
                           "since": since_text}])
    return True


def _held_for_a_person(record: Any, read_state: Callable[[], dict] | None = None) -> bool:
    """Whether the run's open gate holds what only a person may approve: thorough delivery's gating design findings
    (`app.graph.design_gate`) or gating findings about the acceptance suite (`app.graph.suite_gate`). Its timeout
    does not answer it. Never raises."""
    if record is None or not str(getattr(record, "current_stage", "") or "").endswith(":escalation"):
        return False
    try:
        from app.graph import design_gate, suite_gate

        read = read_state or getattr(record, "graph_state", None)
        state = read() if callable(read) else {}
        mode = getattr(record, "delivery_mode", None)
        return (design_gate.held_for_a_person(state or {}, mode)
                or suite_gate.held_for_a_person(state or {}, mode))
    except Exception:  # noqa: BLE001 - unknown is not held: the gate behaves as it did
        logger.debug("Could not read whether %s is held for a person", getattr(record, "run_id", ""), exc_info=True)
        return False


async def _say_it_went_on_by_itself(runner: Any, run_id: str, stage: str, kind: str, minutes: int, why: str) -> None:
    """The run's transcript and its stream say the gate was answered by its time, not by a person. Never raises."""
    try:
        from app.observability.transcript import record

        record(run_id, stage, "gate", event="proceeded_on_its_own", gate=kind, minutes=minutes)
    except Exception:  # noqa: BLE001 - a record must never cost the run
        logger.debug("Could not record the gate's timeout", exc_info=True)
    bus = getattr(runner, "event_bus", None)
    if bus is None:
        return
    try:
        from app.server.events import RunEvent

        point = stage.split(":", 1)[-1] if kind == "review" else ""
        await bus.publish(run_id, RunEvent(
            run_id=run_id, sequence=await bus.next_sequence(run_id), stage=point or stage,
            event_type="review_decision" if kind == "review" else "approval_decision",
            message=why,
            metadata={"action": "approve", "decided_by": "timeout", "minutes": minutes, "review_point": point},
        ))
    except Exception:  # noqa: BLE001 - an event that cannot be sent never stops the sweep
        logger.debug("Could not publish the gate's timeout", exc_info=True)


async def sweep_for_ever(runner: Any) -> None:
    while True:
        await asyncio.sleep(SWEEP_SECONDS)
        try:
            await approve_what_is_due(runner)
        except Exception:  # noqa: BLE001 - a sweep never takes the server down
            logger.warning("The approval-timeout sweep failed", exc_info=True)
        # And stalls and long gates, told to a webhook and an email (plan OP.2).
        from app.server.stall_notices import notify_what_is_stalled

        await notify_what_is_stalled(runner)
