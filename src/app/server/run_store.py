"""Postgres-backed persistence for run metadata.

Run records carry everything the API needs to answer status queries and to
authorise access: identity, ownership, status, stage, documents, timestamps and
the workspace path. The graph *state* (specialist outputs, remediation cycles)
lives in the LangGraph checkpointer keyed by ``thread_id`` and is read from
there, never duplicated here - two copies of the same state drift, and the
metadata copy was previously never written at all, so every API read saw an
empty dict.

Two things this module is careful about:

- **Connections are pooled and always returned**, with a rollback on the error
  path so a failed transaction is never handed to the next borrower.
- **Status transitions are atomic.** ``compare_and_set_status`` performs the
  check and the write in one statement, because the read-then-write pattern it
  replaces allowed two concurrent approvals to both pass the guard.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from contextlib import contextmanager
from typing import Any, Optional

import psycopg2
import psycopg2.errors
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from app.server.runner import RunRecord

from app.server.db_pool import session_options
from app.server.process_local import owned_here
from app.server.schema_lock import lock_schema

logger = logging.getLogger(__name__)

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS runs (
    run_id          TEXT PRIMARY KEY,
    thread_id       TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'created',
    current_stage   TEXT NOT NULL DEFAULT '',
    stage_meaning   TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    error           TEXT,
    review_policy   TEXT NOT NULL DEFAULT '{}',
    reviewer        TEXT NOT NULL DEFAULT 'unassigned',
    auto_approve    BOOLEAN NOT NULL DEFAULT FALSE,
    document_names  TEXT NOT NULL DEFAULT '[]',
    document_paths  TEXT NOT NULL DEFAULT '[]',
    repo_root       TEXT,
    owner           TEXT NOT NULL DEFAULT 'unknown',
    tenant_id       TEXT NOT NULL DEFAULT 'default',
    task_id         TEXT,
    cancel_requested BOOLEAN NOT NULL DEFAULT FALSE,
    model_overrides TEXT NOT NULL DEFAULT '{}',
    delivery_mode   TEXT NOT NULL DEFAULT '',
    local_only      BOOLEAN NOT NULL DEFAULT FALSE,
    approval_timeout_minutes INTEGER,
    completion_gaps   TEXT NOT NULL DEFAULT '[]'
);
"""

_MIGRATIONS = (
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS repo_root TEXT",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS owner TEXT NOT NULL DEFAULT 'unknown'",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default'",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS task_id TEXT",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS cancel_requested BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS model_overrides TEXT NOT NULL DEFAULT '{}'",
    # Why the stop flag was raised: 'cancel' (the default) or 'pause'. The
    # worker stops the same way for both, at a stage boundary; only the status
    # it records differs, and a paused run is resumed, not ended.
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS stop_reason TEXT",
    # The run's own delivery mode, chosen when it starts (`app.delivery`).
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS delivery_mode TEXT NOT NULL DEFAULT ''",
    # Whether the run was started to use the build model only, no frontier
    # model for any stage (`app.models.roles.on_the_build_model_only`).
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS local_only BOOLEAN NOT NULL DEFAULT FALSE",
    # Minutes a gate waits for a person before it approves itself; NULL waits
    # for ever (`app.server.approval_timeouts`).
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS approval_timeout_minutes INTEGER",
    # What the release knew it did not prove: deferred criteria, problems the
    # suite was locked with, an unproven setup (Initiative J.4). A completed
    # run with a non-empty list is never plain "completed" on any surface.
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS completion_gaps TEXT NOT NULL DEFAULT '[]'",
    # The run's own model (`app.models.model_pin`): whether it is kept on the model it last ran on, and that model
    # (a JSON snapshot of the non-secret model settings - never a key). Owned by `set_model_pin` / `set_model_last`,
    # not by `save`.
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS model_pinned BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS model_last TEXT",
    # A name the person gives a run to tell it from the others in the list (never written by `save`: owned by
    # `set_run_name`, so a worker persisting its record cannot undo a rename).
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS run_name TEXT",
    # The run's own switch settings, {name: true|false}, beating the admin page and the environment for this run
    # only (harness review HR2.E.1: both arms of a measurement on one harness version). Owned by
    # `set_switch_overrides` / `switch_overrides`, not by `save`.
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS switch_overrides TEXT NOT NULL DEFAULT '{}'",
    # The person's confirmation that a brief the fit check called too large (red) be run anyway (owner, 2026-12-04):
    # who, when, and the fit confirmed, as JSON. Owned by `set_fit_confirmation` / `fit_confirmation`, not by `save`.
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS fit_confirmation TEXT",
    # Whether the run's review policy was changed while it ran (plan WS.3, `set_review_policy`): then the row's
    # policy is the owner's, and a worker saving the record it loaded before the change does not undo it.
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS review_policy_live BOOLEAN NOT NULL DEFAULT FALSE",
    # How long the run has been paused in all, and since when it is paused now: kept by the database itself, so every
    # way a run is paused (the page, the loop, a worker at a stage boundary) is counted and no process can forget it.
    # A run's time on the page is its time less these (owner, 2026-11-03: pause time is not the run's time).
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS paused_since TIMESTAMPTZ",
    "ALTER TABLE runs ADD COLUMN IF NOT EXISTS paused_seconds DOUBLE PRECISION NOT NULL DEFAULT 0",
    # Every stretch the run was not working counts, not only a pause (owner, 2026-11-08): stopped by a fault, a
    # cancel, or waiting on a person. Measured: a host fault left two runs `failed` for 19 hours, then they were
    # resumed, and the page counted those hours as the runs' time.
    """CREATE OR REPLACE FUNCTION runs_pause_clock() RETURNS trigger AS $clock$
    DECLARE
        stopped CONSTANT text[] := ARRAY['paused', 'failed', 'cancelled', 'waiting_for_approval',
                                         'waiting_for_review', 'waiting_for_budget'];
    BEGIN
        IF NEW.status = ANY(stopped) AND NOT (OLD.status = ANY(stopped)) THEN
            NEW.paused_since := now();
        ELSIF NOT (NEW.status = ANY(stopped)) AND OLD.status = ANY(stopped) THEN
            NEW.paused_seconds := COALESCE(OLD.paused_seconds, 0)
                + GREATEST(EXTRACT(EPOCH FROM now() - COALESCE(OLD.paused_since, now())), 0);
            NEW.paused_since := NULL;
        END IF;
        RETURN NEW;
    END
    $clock$ LANGUAGE plpgsql""",
    "DROP TRIGGER IF EXISTS runs_pause_clock ON runs",
    "CREATE TRIGGER runs_pause_clock BEFORE UPDATE ON runs FOR EACH ROW EXECUTE FUNCTION runs_pause_clock()",
    "CREATE INDEX IF NOT EXISTS runs_tenant_created_idx ON runs (tenant_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS runs_owner_idx ON runs (owner)",
)

# Statements are literal constants - no SQL is assembled from any runtime value.
# Every value that reaches the process is passed as a bound parameter.
#
# Written out in full rather than interpolated from a shared constant so that no
# SQL string in this module is an f-string at all: that keeps the "is any of this
# built from input?" question answerable by reading, not by tracing a variable.
#
# Statements are assembled once, at import, from module constants only. Nothing
# here is built from a value that reaches the process at runtime; every such
# value is passed as a bound parameter.
_INSERT_SQL = """
    INSERT INTO runs (run_id, thread_id, status, current_stage, stage_meaning, created_at, updated_at, error, review_policy, reviewer, auto_approve, document_names, document_paths, repo_root, owner, tenant_id, task_id, cancel_requested, model_overrides, delivery_mode, local_only, approval_timeout_minutes, completion_gaps)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (run_id) DO UPDATE SET
        thread_id        = EXCLUDED.thread_id,
        status           = EXCLUDED.status,
        current_stage    = EXCLUDED.current_stage,
        stage_meaning    = EXCLUDED.stage_meaning,
        updated_at       = EXCLUDED.updated_at,
        error            = EXCLUDED.error,
        review_policy    = CASE WHEN runs.review_policy_live THEN runs.review_policy ELSE EXCLUDED.review_policy END,
        reviewer         = EXCLUDED.reviewer,
        auto_approve     = EXCLUDED.auto_approve,
        document_names   = EXCLUDED.document_names,
        document_paths   = EXCLUDED.document_paths,
        repo_root        = EXCLUDED.repo_root,
        owner            = EXCLUDED.owner,
        tenant_id        = EXCLUDED.tenant_id,
        task_id          = COALESCE(runs.task_id, EXCLUDED.task_id),
        model_overrides  = EXCLUDED.model_overrides,
        delivery_mode    = EXCLUDED.delivery_mode,
        local_only       = EXCLUDED.local_only,
        approval_timeout_minutes = EXCLUDED.approval_timeout_minutes,
        completion_gaps    = EXCLUDED.completion_gaps
"""

_SELECT_ONE_SQL = "SELECT run_id, thread_id, status, current_stage, stage_meaning, created_at, updated_at, error, review_policy, reviewer, auto_approve, document_names, document_paths, repo_root, owner, tenant_id, task_id, cancel_requested, model_overrides, delivery_mode, local_only, approval_timeout_minutes, completion_gaps FROM runs WHERE run_id = %s"
_LIST_ALL_SQL = "SELECT run_id, thread_id, status, current_stage, stage_meaning, created_at, updated_at, error, review_policy, reviewer, auto_approve, document_names, document_paths, repo_root, owner, tenant_id, task_id, cancel_requested, model_overrides, delivery_mode, local_only, approval_timeout_minutes, completion_gaps FROM runs ORDER BY created_at DESC LIMIT %s OFFSET %s"
_LIST_TENANT_SQL = (
    "SELECT run_id, thread_id, status, current_stage, stage_meaning, created_at, updated_at, error, review_policy, reviewer, auto_approve, document_names, document_paths, repo_root, owner, tenant_id, task_id, cancel_requested, model_overrides, delivery_mode, local_only, approval_timeout_minutes, completion_gaps FROM runs WHERE tenant_id = %s ORDER BY created_at DESC LIMIT %s OFFSET %s"
)
_COUNT_ALL_SQL = "SELECT COUNT(*) FROM runs"
_COUNT_TENANT_SQL = "SELECT COUNT(*) FROM runs WHERE tenant_id = %s"
#: Runs holding a worker slot right now. `running` is the only status that
#: occupies one: every pause - approval, review, budget - has released the
#: worker and is waiting on a human.
_COUNT_IN_FLIGHT_SQL = "SELECT COUNT(*) FROM runs WHERE status = 'running' AND run_id <> %s"


def database_url() -> str:
    """Resolved at call time so tests and late-loading secrets are honoured."""
    return os.environ.get("DB_URL", "postgresql://postgres:postgres@localhost:5432/postgres")


#: How long one schema change waits for the runs table before it gives way. A change that waits longer queues every
#: later reader behind it: measured on the live host, an `ALTER ... IF NOT EXISTS` on a column that existed waited for
#: the nightly backup's dump, and every read of `runs` waited behind it until the dump ended - the page answered
#: nothing for four minutes.
_SCHEMA_LOCK_TIMEOUT = "3s"
_SCHEMA_ATTEMPTS = 20
_SCHEMA_RETRY_SECONDS = 3.0

#: The columns, indexes and pause-clock body the statements above leave in place, read from the statements.
_COLUMNS = frozenset(
    re.findall(r"^\s{4}(\w+)\s+[A-Z]", _CREATE_TABLE, re.M)
    + [m for statement in _MIGRATIONS for m in re.findall(r"ADD COLUMN IF NOT EXISTS (\w+)", statement)]
)
_INDEXES = frozenset(m for statement in _MIGRATIONS for m in re.findall(r"CREATE INDEX IF NOT EXISTS (\w+)", statement))
_CLOCK_BODY = next(statement for statement in _MIGRATIONS if "runs_pause_clock()" in statement
                   and "$clock$" in statement).split("$clock$")[1]


def _schema_is_current(cur: Any) -> bool:
    """Whether the runs table already has everything the statements make, read from the catalogue alone.

    The catalogue reads take no lock on `runs`, so a store opened beside a long reader (a backup's dump) neither waits
    for it nor makes later readers wait behind its own DDL. Any doubt reads as not current: the DDL then runs.
    """
    try:
        cur.execute("SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = current_schema() AND table_name = 'runs'")
        if not _COLUMNS <= {row[0] for row in cur.fetchall()}:
            return False
        cur.execute("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema() AND tablename = 'runs'")
        if not _INDEXES <= {row[0] for row in cur.fetchall()}:
            return False
        cur.execute("SELECT p.prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                    "WHERE p.proname = 'runs_pause_clock' AND n.nspname = current_schema()")
        row = cur.fetchone()
        if row is None or row[0] != _CLOCK_BODY:
            return False
        cur.execute("SELECT 1 FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n "
                    "ON n.oid = c.relnamespace WHERE t.tgname = 'runs_pause_clock' AND c.relname = 'runs' "
                    "AND n.nspname = current_schema() AND NOT t.tgisinternal")
        return cur.fetchone() is not None
    except psycopg2.Error:
        return False


class RunStore:
    """Durable store for ``RunRecord`` metadata."""

    _shared: Optional["RunStore"] = None
    _shared_owner: Optional[int] = None
    _shared_lock = threading.Lock()

    def __init__(self, db_url: str | None = None) -> None:
        self._pool = ThreadedConnectionPool(1, 20, db_url or database_url(), options=session_options())
        self._ensure_schema()

    @classmethod
    def shared(cls) -> "RunStore":
        """One store per process.

        Celery previously constructed a RunStore per task, each opening a pool of
        up to 20 connections and never closing it, which exhausted Postgres after
        a few dozen tasks.
        """
        # Per process, not per class: a store built in the Celery parent is
        # inherited by every worker it forks later, and two processes on one
        # connection is a dropped connection. See `app.server.process_local`.
        with cls._shared_lock:
            if cls._shared is None or not owned_here(cls._shared_owner):
                cls._shared = cls()
                cls._shared_owner = os.getpid()
            return cls._shared

    @classmethod
    def reset_shared(cls) -> None:
        with cls._shared_lock:
            # An inherited store is dropped, never closed: closing it here
            # closes the parent's connections.
            if cls._shared is not None and owned_here(cls._shared_owner):
                cls._shared.close()
            cls._shared = None
            cls._shared_owner = None

    def _ensure_schema(self) -> None:
        """Create the runs table and apply the additive migrations.

        Runs when a store is constructed, which happens in the API and in the
        worker, so two processes starting together race on the `CREATE TABLE IF
        NOT EXISTS` unless they are serialised. See `app.server.schema_lock`.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                current = _schema_is_current(cur)
            conn.rollback()
            if current:
                return
            for attempt in range(1, _SCHEMA_ATTEMPTS + 1):
                try:
                    with conn.cursor() as cur:
                        lock_schema(cur)
                        cur.execute(f"SET LOCAL lock_timeout = '{_SCHEMA_LOCK_TIMEOUT}'")
                        cur.execute(_CREATE_TABLE)
                        for statement in _MIGRATIONS:
                            cur.execute(statement)
                    conn.commit()
                    return
                except psycopg2.errors.LockNotAvailable:
                    conn.rollback()
                    if attempt == _SCHEMA_ATTEMPTS:
                        raise
                    logger.warning("The runs table is held by a long reader; schema change attempt %d waits", attempt)
                    time.sleep(_SCHEMA_RETRY_SECONDS)

    @contextmanager
    def get_connection(self):
        # A dead connection is replaced, and one that breaks is not kept (HR2.RT.1).
        from app.server.db_pool import borrowed

        with borrowed(self._pool) as conn:
            yield conn

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    def save(self, record: RunRecord) -> None:
        """Persist a record.

        ``cancel_requested`` is deliberately absent from the UPDATE set: it is
        owned solely by ``request_cancel``. Writing it from an in-memory record
        would let a worker's routine persist reset a cancellation that arrived
        while it was mid-step - which is precisely how the previous
        implementation made cancel a no-op.

        ``task_id`` is the same kind of field: ``set_task_id`` owns it, and a
        save keeps the stored one. A worker's record was loaded before the API
        recorded the task that worker was running, so its routine persist wrote
        the previous task's id back - and a pause revoked a task that no longer
        existed, leaving the run going until its next stage boundary.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    _INSERT_SQL,
                    (
                        record.run_id,
                        record.thread_id,
                        record.status,
                        record.current_stage,
                        record.stage_meaning,
                        record.created_at,
                        record.updated_at,
                        record.error,
                        json.dumps(record.review_policy),
                        record.reviewer,
                        bool(record.auto_approve),
                        json.dumps(record.document_names),
                        json.dumps(record.document_paths),
                        record.repo_root,
                        record.owner,
                        record.tenant_id,
                        record.task_id,
                        bool(record.cancel_requested),
                        json.dumps(record.model_overrides or {}),
                        str(record.delivery_mode or ""),
                        bool(getattr(record, "local_only", False)),
                        getattr(record, "approval_timeout_minutes", None),
                        json.dumps([str(gap) for gap in (getattr(record, "completion_gaps", None) or [])]),
                    ),
                )
            conn.commit()

    def compare_and_set_status(
        self,
        run_id: str,
        expected: str | tuple[str, ...],
        new_status: str,
        *,
        updated_at: str,
        error: str | None = None,
        task_id: str | None = None,
        clear_error: bool = False,
    ) -> bool:
        """Atomically move a run from one status to another.

        Returns False if the run was not in the expected status, which the API
        turns into a 409. Doing the check inside the UPDATE is what makes
        double-submitted approvals and double-clicked start buttons safe.
        """
        expected_tuple = (expected,) if isinstance(expected, str) else tuple(expected)
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE runs
                       SET status = %s,
                           updated_at = %s,
                           error = CASE WHEN %s THEN NULL ELSE COALESCE(%s, error) END,
                           task_id = COALESCE(%s, task_id)
                     WHERE run_id = %s AND status = ANY(%s)
                    """,
                    (new_status, updated_at, clear_error, error, task_id, run_id, list(expected_tuple)),
                )
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def record_stage(self, run_id: str, stage: str, meaning: str, updated_at: str) -> bool:
        """Name the stage a running run has entered; nothing changes unless it is `running`.

        The row was written only when the graph handed control back - at a
        pause or the end - so a run that went through five stages without a
        pause showed the last one that paused for over an hour.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE runs
                       SET current_stage = %s, stage_meaning = %s, updated_at = %s
                     WHERE run_id = %s AND status = 'running'
                    """,
                    (stage, meaning, updated_at, run_id),
                )
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def request_cancel(self, run_id: str, updated_at: str) -> bool:
        """Flag a run for cancellation without clobbering the worker's status.

        The worker checks this between supersteps and stops. Setting the status
        directly (as the previous implementation did) was pointless: the worker's
        next persist overwrote it.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE runs SET cancel_requested = TRUE, stop_reason = 'cancel', updated_at = %s "
                    "WHERE run_id = %s AND status NOT IN ('completed','failed','cancelled')",
                    (updated_at, run_id),
                )
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def request_pause(self, run_id: str, updated_at: str) -> bool:
        """Flag a running run to stop at its next stage boundary and wait to be resumed.

        The same flag a cancel raises, so the worker stops the same way; the
        reason makes it record `paused` and keep everything (see
        `WorkflowRunner._finish_stopped`). Only a running run can be paused: a
        run parked on a person is already waiting.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE runs SET cancel_requested = TRUE, stop_reason = 'pause', updated_at = %s "
                    "WHERE run_id = %s AND status = 'running'",
                    (updated_at, run_id),
                )
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def stop_reason(self, run_id: str) -> str:
        """Why the run's stop flag was raised: 'pause', or 'cancel' for anything else."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT stop_reason FROM runs WHERE run_id = %s", (run_id,))
                row = cur.fetchone()
        return "pause" if row and row[0] == "pause" else "cancel"

    def clear_stop(self, run_id: str) -> None:
        """Lower the stop flag, for a run being resumed."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE runs SET cancel_requested = FALSE, stop_reason = NULL WHERE run_id = %s",
                    (run_id,),
                )
            conn.commit()

    def is_cancel_requested(self, run_id: str) -> bool:
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT cancel_requested FROM runs WHERE run_id = %s", (run_id,))
                row = cur.fetchone()
        return bool(row[0]) if row else False

    def set_task_id(self, run_id: str, task_id: str) -> None:
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE runs SET task_id = %s WHERE run_id = %s", (task_id, run_id))
            conn.commit()

    def model_state(self, run_id: str) -> tuple[bool, dict[str, str]] | None:
        """(pinned, the model the run last ran on) for the run; None when there is no such run.

        Read by the worker on every model request (through a short cache), written by the API, so it has
        its own statement and is not part of the record `save` writes.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT model_pinned, model_last FROM runs WHERE run_id = %s", (run_id,))
                row = cur.fetchone()
        if not row:
            return None
        try:
            last = json.loads(row[1]) if row[1] else {}
        except (TypeError, ValueError):
            last = {}
        return bool(row[0]), {str(k): str(v) for k, v in last.items()} if isinstance(last, dict) else {}

    def switch_overrides(self, run_id: str) -> dict[str, bool]:
        """The run's own switch settings; {} when it has none or there is no such run."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT switch_overrides FROM runs WHERE run_id = %s", (run_id,))
                row = cur.fetchone()
        try:
            found = json.loads(row[0]) if row and row[0] else {}
        except (TypeError, ValueError):
            found = {}
        return {str(k): bool(v) for k, v in found.items()} if isinstance(found, dict) else {}

    def set_switch_overrides(self, run_id: str, overrides: dict[str, bool]) -> bool:
        """Set the run's own switch settings (replacing any); True when the run exists."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE runs SET switch_overrides = %s WHERE run_id = %s",
                            (json.dumps({str(k): bool(v) for k, v in overrides.items()}), run_id))
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def fit_confirmation(self, run_id: str) -> dict[str, Any]:
        """The confirmation a red brief's run was started on; {} when there is none. Never raises."""
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT fit_confirmation FROM runs WHERE run_id = %s", (run_id,))
                    row = cur.fetchone()
            found = json.loads(row[0]) if row and row[0] else {}
        except Exception:  # noqa: BLE001 - a run is never failed by its confirmation's record
            return {}
        return found if isinstance(found, dict) else {}

    def set_fit_confirmation(self, run_id: str, confirmation: dict[str, Any]) -> bool:
        """Keep the confirmation a red brief's run is started on; True when the run exists."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE runs SET fit_confirmation = %s WHERE run_id = %s",
                            (json.dumps(confirmation, default=str), run_id))
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def set_review_policy(self, run_id: str, policy: dict[str, bool]) -> bool:
        """Set the run's review policy while it runs (replacing it); True when the run exists.

        Kept by the row from then on: `save` no longer writes the column for this run, so a worker persisting the
        record it loaded before the change cannot undo it, and the graph reads it at its next gate.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE runs SET review_policy = %s, review_policy_live = TRUE WHERE run_id = %s",
                            (json.dumps({str(k): bool(v) for k, v in policy.items()}), run_id))
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def model_states(self, run_ids: list[str]) -> dict[str, tuple[bool, dict[str, str]]]:
        """`model_state` for several runs with one statement: {run_id: (pinned, the model it last ran on)}.

        The runs list shows each run's pin beside its other controls; asking one run at a time made a page of 50
        runs 50 statements. A run with no row is left out. Never raises: the list is not failed by the pin.
        """
        if not run_ids:
            return {}
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT run_id, model_pinned, model_last FROM runs WHERE run_id = ANY(%s)", (list(run_ids),)
                    )
                    rows = cur.fetchall()
        except Exception:  # noqa: BLE001
            return {}
        found: dict[str, tuple[bool, dict[str, str]]] = {}
        for run_id, pinned, raw in rows:
            try:
                last = json.loads(raw) if raw else {}
            except (TypeError, ValueError):
                last = {}
            found[str(run_id)] = (bool(pinned), {str(k): str(v) for k, v in last.items()} if isinstance(last, dict) else {})
        return found

    def run_names(self, run_ids: list[str]) -> dict[str, str]:
        """{run_id: name} for the runs asked for that have one, with one statement. Never raises."""
        if not run_ids:
            return {}
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT run_id, run_name FROM runs WHERE run_id = ANY(%s) AND COALESCE(run_name, '') <> ''",
                        (list(run_ids),),
                    )
                    return {str(run_id): str(name) for run_id, name in cur.fetchall()}
        except Exception:  # noqa: BLE001 - a list is never failed by a name
            return {}

    def paused_seconds(self, run_ids: list[str]) -> dict[str, float]:
        """{run_id: seconds stopped in all (paused, failed, cancelled, waiting on a person), the stop going on now included
        while the run can still go on} for the runs asked for. Never raises."""
        if not run_ids:
            return {}
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        # The stretch going on now counts only while the run can still go on: a finished run's
                        # time on the page ends where it ended, so its last stop is no part of it.
                        "SELECT run_id, paused_seconds + CASE WHEN status IN ('completed', 'failed', 'cancelled') "
                        "THEN 0 ELSE COALESCE(EXTRACT(EPOCH FROM now() - paused_since), 0) END "
                        "FROM runs WHERE run_id = ANY(%s)",
                        (list(run_ids),),
                    )
                    return {str(run_id): max(float(seconds or 0), 0.0) for run_id, seconds in cur.fetchall()}
        except Exception:  # noqa: BLE001 - a run's time is never failed by its pauses
            return {}

    def set_run_name(self, run_id: str, name: str | None) -> bool:
        """Give the run a name (None or empty clears it); True when the run exists.

        Its own statement, kept out of `save` and its ON CONFLICT update, like the pin: a worker saving its
        in-memory record must not undo what the person typed.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE runs SET run_name = %s WHERE run_id = %s", ((name or None), run_id))
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def set_model_pin(
        self, run_id: str, pinned: bool, *, last: dict[str, str] | None = None, if_unknown: dict[str, str] | None = None
    ) -> bool:
        """Pin the run to its model, or let it follow the settings again; True when the run exists.

        `last` replaces the model the run last ran on (an explicit endpoint to pin to). `if_unknown` fills it
        only when the run has none recorded (a run that began before this existed). Never touched otherwise: a
        pin keeps "the model where it was last run".
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE runs SET model_pinned = %s, "
                    "model_last = CASE WHEN %s::text IS NOT NULL THEN %s::text "
                    "WHEN COALESCE(model_last, '') = '' THEN %s::text ELSE model_last END WHERE run_id = %s",
                    (
                        bool(pinned),
                        json.dumps(last) if last else None,
                        json.dumps(last) if last else None,
                        json.dumps(if_unknown) if if_unknown else None,
                        run_id,
                    ),
                )
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def set_model_last(self, run_id: str, snapshot: dict[str, str]) -> bool:
        """Record the model an unpinned run is running on; False (and nothing written) while the run is pinned.

        The condition is in the statement, so a pin set between the worker reading the flag and writing here
        cannot be overwritten by it.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE runs SET model_last = %s WHERE run_id = %s AND model_pinned = FALSE",
                    (json.dumps(snapshot), run_id),
                )
                changed = cur.rowcount
            conn.commit()
        return changed == 1

    def delete(self, run_id: str) -> None:
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM runs WHERE run_id = %s", (run_id,))
            conn.commit()

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def load(self, run_id: str) -> RunRecord | None:
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(_SELECT_ONE_SQL, (run_id,))
                row = cur.fetchone()
        return self._row_to_record(row) if row else None

    def list_all(
        self,
        *,
        tenant_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[RunRecord]:
        """Return runs newest first, scoped to a tenant and always bounded."""
        bounded_limit = max(1, min(limit, 500))
        bounded_offset = max(0, offset)
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if tenant_id:
                    cur.execute(_LIST_TENANT_SQL, (tenant_id, bounded_limit, bounded_offset))
                else:
                    cur.execute(_LIST_ALL_SQL, (bounded_limit, bounded_offset))
                rows = cur.fetchall()
        return [self._row_to_record(r) for r in rows]

    def document_in_use(self, path: str, *, exclude_run_id: str) -> bool:
        """Whether any other run still references this uploaded file.

        Clones share document paths, so deleting one run must not remove files a
        sibling still needs.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM runs WHERE run_id <> %s AND document_paths LIKE %s LIMIT 1",
                    (exclude_run_id, f"%{path}%"),
                )
                return cur.fetchone() is not None

    def count(self, tenant_id: str | None = None) -> int:
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                if tenant_id:
                    cur.execute(_COUNT_TENANT_SQL, (tenant_id,))
                else:
                    cur.execute(_COUNT_ALL_SQL)
                return int(cur.fetchone()[0])

    def count_in_flight(self, excluding: str = "") -> int:
        """How many runs are executing right now, across every tenant; `excluding` is not counted.

        The run being dispatched is `running` already (its status is set before the dispatch), so the dispatch
        asks with its own id left out: measured at the first deployment to set a limit (4, for a model serving
        four requests at once), a run counted itself, so only three ran, and the refused one stayed `running`.

        Counted in the database rather than from Celery, because the question
        is asked at dispatch by whichever API worker took the request and
        Celery's own inspection is a broadcast with a timeout. The status is
        written before the task is dispatched and cleared by the worker, so
        this is the same fact one join earlier.
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(_COUNT_IN_FLIGHT_SQL, (excluding or "",))
                return int(cur.fetchone()[0])

    @staticmethod
    def _row_to_record(row: dict) -> RunRecord:
        def _json(value: Any, default: Any) -> Any:
            if not value:
                return default
            try:
                return json.loads(value)
            except (TypeError, ValueError):
                logger.warning("Could not decode stored JSON column; using default")
                return default

        return RunRecord(
            run_id=row["run_id"],
            thread_id=row["thread_id"],
            status=row["status"],
            current_stage=row["current_stage"],
            stage_meaning=row["stage_meaning"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            error=row["error"],
            repo_root=row["repo_root"],
            review_policy=_json(row["review_policy"], {}),
            reviewer=row["reviewer"],
            auto_approve=bool(row["auto_approve"]),
            document_names=_json(row["document_names"], []),
            document_paths=_json(row["document_paths"], []),
            owner=row.get("owner") or "unknown",
            tenant_id=row.get("tenant_id") or "default",
            task_id=row.get("task_id"),
            cancel_requested=bool(row.get("cancel_requested")),
            model_overrides=_json(row.get("model_overrides"), {}),
            delivery_mode=str(row.get("delivery_mode") or ""),
            local_only=bool(row.get("local_only")),
            approval_timeout_minutes=row.get("approval_timeout_minutes"),
            completion_gaps=_json(row.get("completion_gaps"), []),
        )

    def close(self) -> None:
        try:
            self._pool.closeall()
        except Exception:  # noqa: BLE001
            logger.debug("Ignoring error closing run store pool", exc_info=True)


__all__ = ["RunStore", "database_url"]
