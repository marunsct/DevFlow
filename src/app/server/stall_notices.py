"""A run that stopped moving, or a gate left waiting on a person, is told to a webhook and an email (plan OP.2).

Gates and stalls reached the browser only: a run that sat at a stage for an
hour, or a review nobody opened, was found when someone next looked. The API
process sweeps once a minute (beside `approval_timeouts`); each finding is sent
once - a marker under `DATA_DIR` keeps the several server processes from each
sending it - to `NOTIFY_WEBHOOK_URL` as JSON, and to `NOTIFY_EMAIL` when an SMTP
host is set. Nothing is sent when neither is set.

A gate is told when it opens, when its deadline is 15 minutes away and when it is parked at its deadline (launch
plan L5, `approval_timeouts`); each notice says the deadline and what happens then.
"""

from __future__ import annotations

import json
import logging
import os
import smtplib
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Callable, Iterable

logger = logging.getLogger(__name__)

#: Minutes a running run may go without a model or tool record before it is called stalled.
STALL_MINUTES = 20
#: Minutes a gate may wait on a person before it is told.
GATE_MINUTES = 30
_WAITING = {"waiting_for_approval": "approval", "waiting_for_review": "review"}
#: How long after a run failed it is still news: a sweep after a restart does not tell of week-old failures.
FAILED_RECENT_MINUTES = 60
#: Minutes before a gate's deadline that a person is told it is near (launch plan L5).
DEADLINE_WARNING_MINUTES = 15
#: What a run whose gate opens with nowhere to send a notice says, and what `loop.sh ready` warns of.
NO_CHANNEL_WARNING = ("No notification channel is configured (NOTIFY_WEBHOOK_URL or NOTIFY_EMAIL with SMTP_HOST): "
                      "nobody is told this gate is waiting. Watch the run page, or set a channel.")


def channels() -> list[str]:
    """The notification channels a notice would go to now: "webhook" and "email" (an email needs `SMTP_HOST`)."""
    found = []
    if os.environ.get("NOTIFY_WEBHOOK_URL"):
        found.append("webhook")
    if os.environ.get("NOTIFY_EMAIL") and os.environ.get("SMTP_HOST"):
        found.append("email")
    return found


def _minutes(env: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(env) or default))
    except ValueError:
        return default


def _when(value: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def last_activity(run_id: str) -> datetime | None:
    """When the run's transcript was last written: its last model or tool record. None when it has none."""
    try:
        from app.observability.transcript import transcript_path

        path = transcript_path(run_id)
        if path is None or not path.exists():
            return None
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    except Exception:  # noqa: BLE001 - nothing known is nothing told
        return None


def findings(records: Iterable[Any], now: datetime,
             activity: Callable[[str], datetime | None] = last_activity,
             action: Callable[[Any], str] | None = None) -> list[dict[str, Any]]:
    """Each run stalled, gate opened, gate near its deadline or waited too long: run, kind, minutes and since when.

    `action` says what a gate does at its deadline ("approve" or "park"); `approval_timeouts.at_deadline` by default.
    """
    stall, gate = _minutes("STALL_MINUTES", STALL_MINUTES), _minutes("GATE_NOTICE_MINUTES", GATE_MINUTES)
    found = []
    for record in records:
        status = str(getattr(record, "status", "") or "")
        if status == "running":
            since = activity(record.run_id)
            kind = "stalled"
            if since is None:
                # No record at all yet: queued behind other runs, never picked up (LR.62). Measured: one run sat nine
                # hours "running" with no transcript, and the sweep, reading only its activity, never told anyone.
                since, kind = _when(getattr(record, "updated_at", None)), "queued"
            if since is not None and (now - since).total_seconds() >= stall * 60:
                found.append({"run_id": record.run_id, "kind": kind, "stage": getattr(record, "current_stage", ""),
                              "minutes": int((now - since).total_seconds() // 60), "since": since.isoformat()})
        elif status == "failed":
            # A stopped run is told once (LR.62): found in the launch review, a run failed overnight and nobody knew
            # until the morning's audit.
            since = _when(getattr(record, "updated_at", None))
            if since is not None and (now - since).total_seconds() <= FAILED_RECENT_MINUTES * 60:
                found.append({"run_id": record.run_id, "kind": "failed", "stage": getattr(record, "current_stage", ""),
                              "minutes": int((now - since).total_seconds() // 60), "since": since.isoformat()})
        elif status in _WAITING:
            since = _when(getattr(record, "updated_at", None))
            if since is None:
                continue
            found.extend(_gate_notices(record, status, since, now, action))
            if (now - since).total_seconds() >= gate * 60:
                found.append({"run_id": record.run_id, "kind": f"{_WAITING[status]} waiting",
                              "stage": getattr(record, "current_stage", ""),
                              "minutes": int((now - since).total_seconds() // 60), "since": since.isoformat()})
    return found


def _gate_notices(record: Any, status: str, since: datetime, now: datetime,
                  action: Callable[[Any], str] | None) -> list[dict[str, Any]]:
    """A gate is told when it opens and again when its deadline is near (launch plan L5), each with its deadline and
    what happens then. Measured: an escalation waited 9.5 hours twice because nobody was told it had opened."""
    from app.server import approval_timeouts

    if approval_timeouts.is_parked(record):
        return []
    deadline = approval_timeouts.deadline_of(record)
    if deadline is None or now >= deadline:
        return []
    left = (deadline - now).total_seconds()
    base = {"run_id": record.run_id, "stage": getattr(record, "current_stage", ""), "gate": _WAITING[status],
            "minutes": int((now - since).total_seconds() // 60), "since": since.isoformat(),
            "deadline": deadline.isoformat(), "at_deadline": (action or approval_timeouts.at_deadline)(record)}
    notices = [{**base, "kind": "gate opened"}]
    if left <= DEADLINE_WARNING_MINUTES * 60:
        notices.append({**base, "kind": "gate deadline near", "minutes_left": max(1, int(left // 60))})
    return notices


def _already_told(finding: dict[str, Any]) -> bool:
    """Whether this finding, for this episode, was sent before; marks it sent when not."""
    folder = Path(os.environ.get("DATA_DIR") or "data") / "loop" / "notified"
    name = f"{finding['run_id']}-{finding['kind'].replace(' ', '_')}-{finding['since'].replace(':', '')}"
    marker = folder / name
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with open(marker, "x", encoding="utf-8"):
            pass
    except FileExistsError:
        return True
    except OSError:
        return False
    return False


def gate_opened_note(record: Any, read_state: Callable[[], dict] | None = None) -> dict[str, Any]:
    """What the run's stream says as a gate opens (launch plan L5): its deadline, what happens then, where a notice
    goes, and a warning when no channel is configured - nobody would then be told it waits.

    Measured: an escalation waited 9.5 hours twice with no channel set and nothing on the run saying so.
    """
    from app.server import approval_timeouts

    deadline = approval_timeouts.deadline_of(record)
    then = approval_timeouts.at_deadline(record, read_state=read_state)
    sent_to = channels()
    finding = {"at_deadline": then, "deadline": deadline.isoformat() if deadline else ""}
    message = f"Deadline {_clock(finding['deadline'])}; then {_then(finding)}."
    if sent_to:
        message = f"{message} A notice goes to: {', '.join(sent_to)}."
    else:
        message = f"{message} {NO_CHANNEL_WARNING}"
    return {"message": message, "gate_deadline": finding["deadline"], "gate_at_deadline": then,
            "notify_channels": sent_to, "warning": "" if sent_to else "no_notification_channel"}


def _then(finding: dict[str, Any]) -> str:
    """What happens at the gate's deadline, in words."""
    if finding.get("at_deadline") == "approve":
        return "it approves itself"
    return "the run is parked as waiting for your decision; it goes on when you decide"


def _clock(value: str) -> str:
    parsed = _when(value)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if parsed else "?"


def _text(finding: dict[str, Any]) -> str:
    kind, stage = finding["kind"], finding.get("stage") or "?"
    if kind == "gate opened":
        return (f"Run {finding['run_id']}: a {finding.get('gate', 'gate')} is waiting for a person (stage {stage}). "
                f"Deadline {_clock(finding.get('deadline', ''))}; then {_then(finding)}.")
    if kind == "gate deadline near":
        return (f"Run {finding['run_id']}: the {finding.get('gate', 'gate')} at stage {stage} reaches its deadline in "
                f"{finding.get('minutes_left', '?')} minute(s), at {_clock(finding.get('deadline', ''))}; "
                f"then {_then(finding)}.")
    if kind == "gate expired":
        return (f"Run {finding['run_id']}: nobody decided its gate at stage {stage} within {finding['minutes']} "
                "minute(s). The run is parked as waiting for your decision; nothing was lost, and it goes on when "
                "you decide.")
    if kind == "stalled":
        return (f"Run {finding['run_id']} has had no model or tool activity for {finding['minutes']} minutes "
                f"(stage {finding['stage'] or '?'}).")
    return (f"Run {finding['run_id']}: a {finding['kind'].split()[0]} has waited {finding['minutes']} minutes "
            f"for a person (stage {finding['stage'] or '?'}).")


def send_webhook(url: str, finding: dict[str, Any]) -> None:
    body = json.dumps({**finding, "text": _text(finding)}).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=5):
        pass


def send_email(to: str, finding: dict[str, Any]) -> None:
    host = os.environ.get("SMTP_HOST") or ""
    if not host:
        return
    message = EmailMessage()
    message["Subject"] = f"DevFlow: {finding['kind']} - {finding['run_id']}"
    message["From"] = os.environ.get("SMTP_FROM") or to
    message["To"] = to
    message.set_content(_text(finding))
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT") or 587), timeout=10) as smtp:
        if os.environ.get("SMTP_USER"):
            smtp.starttls()
            smtp.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD") or "")
        smtp.send_message(message)


def notify(found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Send each finding not sent before; the ones sent. Never raises."""
    webhook, email = os.environ.get("NOTIFY_WEBHOOK_URL") or "", os.environ.get("NOTIFY_EMAIL") or ""
    if not webhook and not email:
        return []
    sent = []
    for finding in found:
        if _already_told(finding):
            continue
        for channel, send, target in (("webhook", send_webhook, webhook), ("email", send_email, email)):
            if not target:
                continue
            try:
                send(target, finding)
            except Exception as error:  # noqa: BLE001 - one channel down is not the other
                logger.warning("Could not send the %s notice for %s: %s", channel, finding["run_id"], type(error).__name__)
        sent.append(finding)
    return sent


async def notify_what_is_stalled(runner: Any, now: datetime | None = None) -> list[dict[str, Any]]:
    """The sweep's step: find and send. Never raises."""
    try:
        records = runner.run_store.list_all(limit=500, offset=0)
        return notify(findings(records, now or datetime.now(timezone.utc)))
    except Exception:  # noqa: BLE001 - a sweep never takes the server down
        logger.warning("The stall sweep failed", exc_info=True)
        return []


__all__ = ["NO_CHANNEL_WARNING", "channels", "findings", "notify", "notify_what_is_stalled"]
