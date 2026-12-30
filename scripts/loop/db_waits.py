"""The database sessions waiting for a lock, named, for `loop.sh ready` (on the host, no model).

    docker exec <db> psql ... -tA -F $'\\x1f' -c "<QUERY>" | python3 scripts/loop/db_waits.py [--floor 30]

A start waits on the database: a read queued behind a schema change, which itself waited on the nightly dump, waited
for the whole dump, and `ready` said ALL READY over it, because it looked at the disk and the model only. Each row of
the query is one session waiting for a lock: its process id, how long it has waited, its statement, and the sessions
holding it up. A wait of at least `--floor` seconds (`READY_LOCK_WAIT_SECONDS`, default 30) is printed as a
`NOT READY database:` line naming both statements, and the exit status is 1; none, 0.
"""
from __future__ import annotations

import argparse
import os
import sys

#: Fields are separated by the unit separator: a statement may hold any printable character.
SEPARATOR = "\x1f"

QUERY = (
    "select a.pid, extract(epoch from now() - coalesce(a.query_start, now()))::int, "
    "left(regexp_replace(a.query, '\\s+', ' ', 'g'), 160), "
    "coalesce((select string_agg(b.pid || ' (' || coalesce(b.state, '') || '): ' || "
    "left(regexp_replace(b.query, '\\s+', ' ', 'g'), 120), ' ; ') from pg_stat_activity b "
    "where b.pid = any(pg_blocking_pids(a.pid))), '') "
    "from pg_stat_activity a where a.wait_event_type = 'Lock' and a.datname = current_database() "
    "order by 2 desc"
)

DEFAULT_FLOOR_SECONDS = 30


def waits(text: str, floor: int = DEFAULT_FLOOR_SECONDS) -> list[str]:
    """One `NOT READY database:` line per session that has waited at least `floor` seconds for a lock."""
    out = []
    for row in text.splitlines():
        parts = row.split(SEPARATOR)
        if len(parts) != 4 or not parts[0].strip().isdigit():
            continue
        pid, seconds, statement, blockers = parts
        try:
            waited = int(seconds)
        except ValueError:
            continue
        if waited < floor:
            continue
        held_by = f"; held up by {blockers.strip()}" if blockers.strip() else ""
        out.append(f"NOT READY database: session {pid.strip()} has waited {waited} s for a lock: "
                   f"{statement.strip()}{held_by}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--floor", type=int, default=int(os.environ.get("READY_LOCK_WAIT_SECONDS")
                                                         or DEFAULT_FLOOR_SECONDS))
    parser.add_argument("--query", action="store_true", help="print the query to run and stop")
    args = parser.parse_args(argv)
    if args.query:
        print(QUERY)
        return 0
    lines = waits(sys.stdin.read(), args.floor)
    for line in lines:
        print(line)
    return 1 if lines else 0


if __name__ == "__main__":
    raise SystemExit(main())
