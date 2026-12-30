"""Borrowing a connection from a psycopg2 pool so that a dead one is never handed out twice (harness review HR2.RT.1).

After a Postgres restart every connection the pools held was dead, and each was lent out again: the first request
on each failed, and a connection broken mid-use went back to the pool to fail the next borrower too. A connection
idle for a while is checked with one cheap query before it is lent, and replaced once if it is dead; one that breaks
while lent is closed on its way back instead of being kept.
"""
from __future__ import annotations

import logging
import os
import re
import time
from contextlib import contextmanager
from typing import Any, Iterator

logger = logging.getLogger(__name__)

#: A connection idle this long is checked before it is lent: a restart kills idle connections without a word.
CHECK_AFTER_IDLE_SECONDS = 30.0
_LAST_USED: dict[int, float] = {}


def _broken_errors() -> tuple[type[BaseException], ...]:
    try:
        import psycopg2

        return (psycopg2.OperationalError, psycopg2.InterfaceError)
    except ImportError:  # pragma: no cover - psycopg2 is a dependency of every store that pools
        return ()


def _alive(conn: Any) -> bool:
    if getattr(conn, "closed", 0):
        return False
    if time.monotonic() - _LAST_USED.get(id(conn), 0.0) < CHECK_AFTER_IDLE_SECONDS:
        return True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        conn.rollback()
        return True
    except _broken_errors():
        return False


def _a_live_connection(pool: Any) -> Any:
    conn = pool.getconn()
    if _alive(conn):
        return conn
    logger.warning("A pooled database connection was dead (the server restarted?); replacing it")
    _LAST_USED.pop(id(conn), None)
    pool.putconn(conn, close=True)
    return pool.getconn()


@contextmanager
def borrowed(pool: Any) -> Iterator[Any]:
    """A connection from `pool`, rolled back and returned after; closed instead when it broke while lent."""
    conn = _a_live_connection(pool)
    broken = False
    try:
        yield conn
    except _broken_errors():
        broken = True
        raise
    except Exception:
        try:
            conn.rollback()
        except _broken_errors():
            broken = True
        raise
    finally:
        if not broken:
            try:
                conn.rollback()
            except _broken_errors():
                broken = True
            except Exception:  # noqa: BLE001 - a rollback that fails for another reason leaves the connection usable
                pass
        if broken or getattr(conn, "closed", 0):
            _LAST_USED.pop(id(conn), None)
            pool.putconn(conn, close=True)
        else:
            _LAST_USED[id(conn)] = time.monotonic()
            pool.putconn(conn)


#: How long a harness session waits for a lock before the statement fails (`DB_LOCK_TIMEOUT`), and how long one may
#: sit idle inside a transaction before the server ends it (`DB_IDLE_IN_TRANSACTION_TIMEOUT`); "0" turns either off.
#: The database had neither: a statement queued behind a schema change that itself waited on the nightly dump waited
#: for the whole dump, silently, and a start waiting on it hung until the caller's own time limit killed it.
DEFAULT_LOCK_TIMEOUT = "30s"
DEFAULT_IDLE_IN_TRANSACTION_TIMEOUT = "10min"
_DURATION = re.compile(r"^\d+(ms|s|min|h)?$")


def _duration(name: str, default: str) -> str:
    value = (os.environ.get(name) or "").strip().replace(" ", "")
    if not value:
        return default
    if _DURATION.match(value):
        return value
    logger.warning("%s=%r is not a duration such as 30s or 10min; %s is used", name, value, default)
    return default


def session_options() -> str:
    """The server settings every harness session opens with (libpq `options`): bounded lock and idle waits."""
    lock = _duration("DB_LOCK_TIMEOUT", DEFAULT_LOCK_TIMEOUT)
    idle = _duration("DB_IDLE_IN_TRANSACTION_TIMEOUT", DEFAULT_IDLE_IN_TRANSACTION_TIMEOUT)
    return f"-c lock_timeout={lock} -c idle_in_transaction_session_timeout={idle}"


__all__ = ["CHECK_AFTER_IDLE_SECONDS", "DEFAULT_IDLE_IN_TRANSACTION_TIMEOUT", "DEFAULT_LOCK_TIMEOUT", "borrowed",
           "session_options"]
