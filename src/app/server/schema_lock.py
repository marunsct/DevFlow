"""One advisory lock, taken before any `CREATE TABLE IF NOT EXISTS`.

`IF NOT EXISTS` is not the protection it reads as. In PostgreSQL it is not
atomic against a concurrent session: two sessions both check for the table, both
find it absent, and both proceed to create it. The loser fails on
`pg_type_typname_nsp_index` - the unique index over the rowtype PostgreSQL
creates alongside every table - with `duplicate key value violates unique
constraint`, which names an internal index and does not mention the table the
caller was creating.

This system arranges for that collision in three separate places:

- `auth.init_db` runs in every gunicorn worker's lifespan, and `WEB_CONCURRENCY`
  defaults to 4, so four sessions create the schema simultaneously on first boot.
- `run_store.RunStore._ensure_schema` runs when a store is constructed, in both
  the API and the worker.
- `runtime_settings` creates its two tables lazily on six different read and
  write paths, so two concurrent *requests* can race - not just two processes at
  startup.

Measured on 2026-09-21 against a fresh `devflow_pgdata` volume: three of four
`app` workers failed to boot on two of three cold starts, and gunicorn halted
with `HaltServer 'Worker failed to boot.' 3`.

What kept it invisible is that it heals. Docker restarts the container, the
winner's schema is committed, every `IF NOT EXISTS` is now satisfied, and the
second boot works - so the symptom is a service that took two goes to start,
which reads as a slow database rather than a failure. It fires only against an
empty database, so the only people who meet it are the ones setting the project
up for the first time, who have the least context for diagnosing it.

The lock is transaction-scoped deliberately. `pg_advisory_lock` is held until it
is explicitly released or the session ends, so a process that dies mid-migration
leaves every other process blocked on a lock nothing will release.
`pg_advisory_xact_lock` is released when the transaction commits *or* rolls
back, including on the raise, so the failure mode is one worker erroring rather
than all of them hanging.
"""

from __future__ import annotations

from typing import Iterable, Mapping

SCHEMA_INIT_LOCK_KEY = 8_014_651_003_271_004_001
"""Advisory-lock key serialising schema creation across processes.

An arbitrary constant. It only has to be stable across releases and distinct
from any other advisory lock in this database; nothing reads it as a number.
One key covers all three schemas rather than one key each, because the cost of
over-serialising is that a second process waits a few milliseconds at startup,
and the cost of getting per-key allocation wrong is this bug again.
"""


def lock_schema(cursor) -> None:
    """Block until this transaction may create schema objects.

    Call before the first `CREATE`, on the same transaction that does the
    creating: the lock lifetime is the transaction's, so taking it on a
    different connection protects nothing.

    Callers that reach a database which does not implement advisory locks - the
    SQLite checkpointer path - should not call this at all rather than expect it
    to degrade; it is PostgreSQL-specific by construction.
    """
    cursor.execute("SELECT pg_advisory_xact_lock(%s)", (SCHEMA_INIT_LOCK_KEY,))


def lock_schema_for_the_session(cursor) -> None:
    """Take the same lock without holding a transaction open.

    `lock_schema` is transaction-scoped, which is right for creating tables
    and wrong for anything that runs `CREATE INDEX CONCURRENTLY`. That
    statement cannot run inside a transaction block, so it executes on
    another connection, and before it can finish it waits for every
    transaction that overlaps it to end. A caller holding
    `pg_advisory_xact_lock` is exactly such a transaction, and it is waiting
    for the index build to return. Neither side can move.

    Observed on 2026-09-23 while a suite sat for thirty minutes at
    `tests/test_api_contract.py`:

        pid 77 | idle in transaction | SELECT pg_advisory_xact_lock($1)
        pid 78 | active | Lock | virtualxid |
                 CREATE INDEX CONCURRENTLY IF NOT EXISTS checkpoints_...

    LangGraph's `PostgresSaver.setup()` issues three of those indexes, and it
    is third-party code this project calls rather than owns. It fires only
    when the index does not already exist - so a fresh database always, an
    established one never, which is why it reads as an occasional slow start.

    Session-scoped instead. The lock is held by the connection rather than by
    a transaction, so nothing this holds blocks a concurrent index build, and
    two processes still take turns. Release it with `unlock_schema` in a
    `finally`: unlike the transaction-scoped form it is not released for you.
    A process that dies releases it anyway, because the lock dies with the
    connection.
    """
    cursor.execute("SELECT pg_advisory_lock(%s)", (SCHEMA_INIT_LOCK_KEY,))


def unlock_schema(cursor) -> None:
    """Release `lock_schema_for_the_session`. Safe to call when not held."""
    cursor.execute("SELECT pg_advisory_unlock(%s)", (SCHEMA_INIT_LOCK_KEY,))


def ensure_table(cursor, table: str, create_sql: str) -> None:
    """Create `table` if it is missing, without serialising the common case.

    `lock_schema` is the right tool for a migration that runs once at startup.
    It is the wrong tool for `runtime_settings`, which issues its
    `CREATE TABLE IF NOT EXISTS` on six *request* paths: taking a global
    advisory lock on every settings read would make concurrent reads queue
    behind each other for a table that has existed since the first boot.

    Measured while building this: with the lock taken unconditionally, 24
    concurrent readers exhausted the 20-connection pool, because each one sat on
    a pooled connection while waiting its turn. `PoolError: connection pool
    exhausted` on a read-only path is a worse bug than the one being fixed.

    So: check first, and only pay for the lock when there is something to do.
    The check is `to_regclass`, a catalogue lookup with no lock of its own. The
    re-check after acquiring is what makes it correct rather than merely fast -
    between the first check and the lock, another session may have created the
    table and committed, and creating it twice is the original bug.
    """
    cursor.execute("SELECT to_regclass(%s)", (table,))
    row = cursor.fetchone()
    if row and row[0] is not None:
        return

    lock_schema(cursor)
    # Re-check under the lock: the winner may have finished while we queued.
    cursor.execute("SELECT to_regclass(%s)", (table,))
    row = cursor.fetchone()
    if row and row[0] is not None:
        return
    cursor.execute(create_sql)


#: How long a schema change waits for a table lock before it gives up. A change waits behind any session that has read
#: the table (a backup's dump holds its share lock for half an hour), and while it waits every later reader of the
#: table queues behind it: a bounded wait fails one caller, an unbounded one stops every reader.
SCHEMA_LOCK_TIMEOUT = "3s"


def _schema_present(cursor, table: str, columns: Iterable[str], indexes: Iterable[str]) -> bool:
    """Whether `table`, its `columns` and its `indexes` exist, read from the catalogue alone (no lock on the table)."""
    cursor.execute("SELECT to_regclass(%s)", (table,))
    row = cursor.fetchone()
    if not row or row[0] is None:
        return False
    wanted_columns = set(columns)
    if wanted_columns:
        cursor.execute("SELECT column_name FROM information_schema.columns "
                       "WHERE table_schema = current_schema() AND table_name = %s", (table,))
        if not wanted_columns <= {found[0] for found in cursor.fetchall()}:
            return False
    wanted_indexes = set(indexes)
    if wanted_indexes:
        cursor.execute("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema() AND tablename = %s",
                       (table,))
        if not wanted_indexes <= {found[0] for found in cursor.fetchall()}:
            return False
    return True


def ensure_schema(cursor, table: str, create_sql: str, *, columns: Mapping[str, str] | None = None,
                  indexes: Mapping[str, str] | None = None, lock_timeout: str = SCHEMA_LOCK_TIMEOUT) -> bool:
    """Bring `table` up to date - created, every column of `columns` and index of `indexes` present - changing the
    schema only when the catalogue says it is behind. True when a change was made.

    `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` is not free when the column exists: it takes the table's exclusive
    lock first and looks second. On a read path that meant every read queued behind any long reader of the table -
    measured: two such statements on the saved model profiles, run by a start's read, were cancelled at the minute the
    nightly dump held the table. So the common case is three catalogue reads and nothing else; a change, when one is
    needed, is serialised by `lock_schema` and waits at most `lock_timeout` for the table, failing with
    `LockNotAvailable` rather than holding every reader behind it.

    `columns` maps a column name to the statement that adds it, `indexes` an index name to the one that creates it.
    """
    columns = dict(columns or {})
    indexes = dict(indexes or {})
    if _schema_present(cursor, table, columns, indexes):
        return False
    lock_schema(cursor)
    cursor.execute(f"SET LOCAL lock_timeout = '{lock_timeout}'")
    if _schema_present(cursor, table, columns, indexes):  # another process finished it while this one queued
        return False
    cursor.execute(create_sql)
    for statement in (*columns.values(), *indexes.values()):
        cursor.execute(statement)
    return True


__all__ = [
    "SCHEMA_INIT_LOCK_KEY",
    "SCHEMA_LOCK_TIMEOUT",
    "ensure_schema",
    "ensure_table",
    "lock_schema",
    "lock_schema_for_the_session",
    "unlock_schema",
]
