"""Reading the saved model profiles, or opening the instructions store, beside a long reader neither waits for it nor
makes later readers wait.

Measured on the live host: a start reads the saved model profiles twice, and each read ran
`ALTER TABLE model_profiles ADD COLUMN IF NOT EXISTS ...` on a column that existed. An `ALTER TABLE` takes the table's
exclusive lock before it looks, so while the nightly dump held the table every start waited, and the two statements
were cancelled at the minute of the dump. The instructions store, built in every new pool process, had the same shape
and held the schema lock while it waited, so every new pool process queued behind it.
"""
from __future__ import annotations

import threading

import psycopg2

from app.server.run_store import database_url


SOME_MODEL = {"model_name": "a-model", "llm_provider": "local", "openai_base_url": "http://m/v1"}


def _reader_holding(table: str):
    """A session that read `table` and keeps its transaction open: the dump's share lock."""
    reader = psycopg2.connect(database_url())
    reader.cursor().execute(f"SELECT 1 FROM {table} LIMIT 1")
    return reader


def _a_later_read_of(table: str) -> None:
    later = psycopg2.connect(database_url())
    try:
        cur = later.cursor()
        cur.execute("SET statement_timeout = '3s'")
        cur.execute(f"SELECT count(*) FROM {table}")  # QueryCanceled if it queued behind a waiting ALTER
        assert cur.fetchone() is not None
    finally:
        later.close()


def _in_a_thread(work) -> threading.Thread:
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


def test_listing_the_saved_profiles_beside_a_long_reader_returns_at_once(setup_db):
    from app.server import model_profiles

    saved = model_profiles.remember(SOME_MODEL)  # the table exists, as it does on a deployment
    model_profiles.forget(saved["id"])
    reader = _reader_holding("model_profiles")
    listed: list[list] = []
    try:
        listing = _in_a_thread(lambda: listed.append(model_profiles.list_profiles()))
        listing.join(timeout=5)
        assert not listing.is_alive(), "listing the saved profiles waited for the long reader"
        _a_later_read_of("model_profiles")
        assert len(listed) == 1
    finally:
        reader.rollback()
        reader.close()


def test_opening_the_instructions_store_beside_a_long_reader_returns_at_once(setup_db):
    from app.server.plugin_store import PluginStore

    PluginStore.shared()  # the table exists, as it does on a deployment
    reader = _reader_holding("plugin_instructions")
    opened: list[PluginStore] = []
    try:
        opening = _in_a_thread(lambda: opened.append(PluginStore()))
        opening.join(timeout=5)
        assert not opening.is_alive(), "opening the instructions store waited for the long reader"
        _a_later_read_of("plugin_instructions")
    finally:
        reader.rollback()
        reader.close()


def test_the_api_starts_while_a_dump_holds_the_sign_in_tables(setup_db):
    """Measured on one deploy inside the nightly dump: each start altered the accounts table, timed out behind the
    dump and ended, so the API was down and every paused run stayed paused for as long as the dump ran."""
    from app.server import auth

    auth.init_db()  # the tables exist, as they do on a deployment
    readers = [_reader_holding("users"), _reader_holding("audit_log")]
    started: list[bool] = []
    try:
        starting = _in_a_thread(lambda: (auth.init_db(), started.append(True)))
        starting.join(timeout=5)
        assert not starting.is_alive(), "the start waited for the long reader"
        _a_later_read_of("users")
        assert started == [True]
    finally:
        for reader in readers:
            reader.rollback()
            reader.close()


def test_a_profiles_table_made_before_its_later_column_still_gains_it(setup_db):
    from app.server import model_profiles
    from app.server.auth import get_db_connection

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS model_profiles")
            cur.execute("CREATE TABLE model_profiles (id TEXT PRIMARY KEY, label TEXT NOT NULL, settings TEXT NOT NULL,"
                        " updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_by TEXT)")
        conn.commit()

    model_profiles.remember(SOME_MODEL)

    [saved] = model_profiles.list_profiles("build")
    assert saved["target"] == "build" and saved["model_name"] == "a-model"
    model_profiles.forget(saved["id"])
