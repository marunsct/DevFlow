"""A harness session's wait for a lock has a limit, so a start waiting on a held table fails with the lock named.

The database had no lock timeout and no idle-in-transaction timeout. A start's read queued behind a schema change that
itself waited on the nightly dump, and waited for the whole dump: nothing was logged, and the loop's start hung until
its caller's own time limit killed it, leaving its queue line claimed.
"""
from __future__ import annotations

import threading

import psycopg2
import psycopg2.errors
import pytest

from app.server.run_store import RunStore, database_url


def test_a_read_of_a_table_another_session_holds_fails_within_the_declared_limit(setup_db, monkeypatch):
    monkeypatch.setenv("DB_LOCK_TIMEOUT", "1s")
    store = RunStore()
    holder = psycopg2.connect(database_url())  # stands for a schema change waiting on a long reader
    holder.cursor().execute("LOCK TABLE runs IN ACCESS EXCLUSIVE MODE")
    outcome: list[BaseException | object] = []

    def read() -> None:
        try:
            outcome.append(store.load("run-that-is-not-there"))
        except BaseException as exc:  # noqa: BLE001 - the error is the outcome under test
            outcome.append(exc)

    reading = threading.Thread(target=read, daemon=True)
    try:
        reading.start()
        reading.join(timeout=10)
        assert not reading.is_alive(), "the read waited on the held table without a limit"
    finally:
        holder.rollback()
        holder.close()
        reading.join(timeout=10)
        store.close()
    [error] = outcome
    assert isinstance(error, psycopg2.errors.LockNotAvailable)


@pytest.mark.parametrize("declared, expected", [("", "30s"), ("5s", "5s"), ("0", "0"), ("1; DROP TABLE runs", "30s")])
def test_the_lock_limit_is_the_declared_duration_or_the_default(setup_db, monkeypatch, declared, expected):
    monkeypatch.setenv("DB_LOCK_TIMEOUT", declared)
    store = RunStore()
    try:
        with store.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SHOW lock_timeout")
                shown = cur.fetchone()[0]
    finally:
        store.close()
    assert shown == expected


def test_an_idle_transaction_has_a_limit_too(setup_db, monkeypatch):
    monkeypatch.delenv("DB_IDLE_IN_TRANSACTION_TIMEOUT", raising=False)
    store = RunStore()
    try:
        with store.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SHOW idle_in_transaction_session_timeout")
                shown = cur.fetchone()[0]
    finally:
        store.close()
    assert shown == "10min"
