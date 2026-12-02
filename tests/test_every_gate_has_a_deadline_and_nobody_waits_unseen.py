"""Every gate has a deadline, and nobody waits at one unseen (launch plan L5).

Measured: an escalation waited 9.5 hours, twice, with nobody told - no notification channel was set and nothing on
the run said so - and the owner's medium run then failed. Now a gate with no timeout of its own reaches a deadline
(`GATE_DEADLINE_MINUTES`, 60 by default); a gate only a person may decide is parked there rather than approved, and
an answer later resumes it with nothing lost. A gate is told when it opens and 15 minutes before its deadline, and a
run whose gate opens with no channel set says so.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from app.server import approval_timeouts, stall_notices
from app.server.events import EventBus
from app.server.runner import WorkflowRunner

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.IGNORECASE)


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.redis_client import reset_clients

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    monkeypatch.delenv("GATE_DEADLINE_MINUTES", raising=False)
    return WorkflowRunner(EventBus(), run_store=run_store)


@pytest.fixture
def dispatched(monkeypatch):
    calls = []

    class _AsyncResult:
        id = "task-2"

    import app.server.tasks as tasks_module

    monkeypatch.setattr(tasks_module.execute_workflow_run, "delay", lambda **kw: calls.append(kw) or _AsyncResult())
    return calls


@pytest.fixture
def webhook(tmp_path, monkeypatch):
    """The notification webhook, the edge: what would have been posted to it."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("NOTIFY_WEBHOOK_URL", "https://hooks.example/notify")
    monkeypatch.delenv("NOTIFY_EMAIL", raising=False)
    posted = []
    monkeypatch.setattr(stall_notices, "send_webhook", lambda url, finding: posted.append(finding))
    return posted


def _waiting(runner, waited_minutes, *, run_id="run-1", status="waiting_for_review", stage="awaiting_user_review:release",
             error=None):
    record = runner.register_run(
        run_id=run_id, thread_id=f"thread-{run_id}", document_names=["brief.md"],
        document_paths=["/tmp/brief.md"], owner="alice", tenant_id="acme",
    )
    record.status, record.current_stage, record.error = status, stage, error
    record.updated_at = (datetime.now(timezone.utc) - timedelta(minutes=waited_minutes)).isoformat()
    runner.run_store.save(record)
    return record


async def test_a_gate_with_no_timeout_past_its_deadline_is_parked_for_a_person_and_told(runner, dispatched, webhook):
    opened = _waiting(runner, 61)

    await approval_timeouts.approve_what_is_due(runner)

    after = runner.run_store.load("run-1")
    assert after.status == "waiting_for_review"  # not approved: nobody may approve it but a person
    assert after.error.startswith("Waiting for decision expired:")
    assert after.updated_at == opened.updated_at  # its waiting time is kept
    assert runner.run_store.count_in_flight() == 0  # it holds no run slot
    assert dispatched == []
    assert [notice["kind"] for notice in webhook] == ["gate expired"]


async def test_a_parked_gate_is_parked_and_told_once(runner, dispatched, webhook):
    _waiting(runner, 61)

    await approval_timeouts.approve_what_is_due(runner)
    await approval_timeouts.approve_what_is_due(runner)

    assert [notice["kind"] for notice in webhook] == ["gate expired"]


async def test_an_answer_resumes_a_parked_gate_and_the_run_no_longer_says_it_expired(runner, dispatched):
    from app.graph.workflow import approve_decision

    _waiting(runner, 61, error="Waiting for decision expired: nobody decided this review within 60 minute(s).")

    await runner.submit_review("run-1", approve_decision())

    after = runner.run_store.load("run-1")
    assert after.status == "running" and not after.error
    assert len(dispatched) == 1 and dispatched[0]["decision_payload"]["type"] == "review"


async def test_a_gate_before_its_deadline_is_left_waiting(runner, dispatched, webhook):
    _waiting(runner, 59)

    await approval_timeouts.approve_what_is_due(runner)

    assert not runner.run_store.load("run-1").error


def test_the_gate_deadline_follows_the_setting(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setenv("GATE_DEADLINE_MINUTES", "90")
    record = SimpleNamespace(status="waiting_for_approval", approval_timeout_minutes=None, current_stage="s",
                             updated_at="2026-10-18T03:00:00+00:00")

    assert approval_timeouts.deadline_of(record) == datetime(2026, 10, 18, 4, 30, tzinfo=timezone.utc)
    assert approval_timeouts.at_deadline(record) == "park"


def test_the_runs_list_gives_a_gate_with_no_timeout_its_deadline_and_says_it_parks(client, monkeypatch):
    from app.server.run_store import RunStore
    from app.server.runner import RunRecord

    monkeypatch.delenv("GATE_DEADLINE_MINUTES", raising=False)
    waiting = RunRecord(run_id="run-a", thread_id="t", document_names=[], document_paths=[],
                        status="waiting_for_review", updated_at="2026-10-18T03:00:00+00:00")
    monkeypatch.setattr(RunStore, "list_all", lambda self, **kwargs: [waiting])
    monkeypatch.setattr(RunStore, "count", lambda self, *args, **kwargs: 1)

    (run,) = client.get("/api/runs").json()["runs"]

    assert run["gate_deadline"].startswith("2026-10-18T04:00:00")
    assert run["gate_at_deadline"] == "park"


def _a_record(waited_minutes, now, **extra):
    from types import SimpleNamespace

    return SimpleNamespace(run_id="run-1", status="waiting_for_review", approval_timeout_minutes=None,
                           current_stage="awaiting_user_review:release", error=None,
                           updated_at=(now - timedelta(minutes=waited_minutes)).isoformat(), **extra)


def test_a_gate_is_told_as_it_opens_and_again_fifteen_minutes_before_its_deadline(monkeypatch):
    monkeypatch.delenv("GATE_DEADLINE_MINUTES", raising=False)
    now = datetime(2026, 10, 18, 12, 0, tzinfo=timezone.utc)

    just_opened = stall_notices.findings([_a_record(1, now)], now)
    near = stall_notices.findings([_a_record(46, now)], now)

    assert [(f["kind"], f["at_deadline"]) for f in just_opened] == [("gate opened", "park")]
    assert [f["kind"] for f in near] == ["gate opened", "gate deadline near", "review waiting"]
    assert near[1]["minutes_left"] == 14 and near[1]["deadline"].startswith("2026-10-18T12:14")


def test_a_gate_that_opens_with_no_channel_set_says_nobody_is_told(monkeypatch):
    monkeypatch.delenv("NOTIFY_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("NOTIFY_EMAIL", raising=False)
    now = datetime.now(timezone.utc)

    said = stall_notices.gate_opened_note(_a_record(0, now))

    assert said["warning"] == "no_notification_channel" and said["notify_channels"] == []
    assert "No notification channel is configured" in said["message"]
    assert said["gate_at_deadline"] == "park" and said["gate_deadline"]


def test_a_gate_that_opens_with_a_webhook_set_carries_no_warning(monkeypatch):
    monkeypatch.setenv("NOTIFY_WEBHOOK_URL", "https://hooks.example/notify")

    said = stall_notices.gate_opened_note(_a_record(0, datetime.now(timezone.utc)))

    assert said["warning"] == "" and said["notify_channels"] == ["webhook"]


def test_what_a_person_reads_about_a_gate_names_no_banned_word(monkeypatch):
    monkeypatch.delenv("NOTIFY_WEBHOOK_URL", raising=False)
    now = datetime.now(timezone.utc)
    record = _a_record(50, now)
    texts = [approval_timeouts.parked_message("review", 60), stall_notices.NO_CHANNEL_WARNING,
             stall_notices.gate_opened_note(record)["message"],
             *(stall_notices._text(finding) for finding in stall_notices.findings([record], now)),  # noqa: SLF001
             stall_notices._text({"run_id": "r", "kind": "gate expired", "stage": "s", "minutes": 60})]  # noqa: SLF001

    assert not [text for text in texts if BANNED.search(text)]
