"""How many model calls in flight a deploy waits for (`loop.sh deploy`, `app.models.call_gate`; LF.1801).

Run inside the worker (`in_worker`), since a call's marker names the worker process that made it. Each marker under
`<gate>/inflight/` is `<run>__<server>__<pid>-<id>`. A deploy waits for one only while:

- its process still runs: a pause or cancel that ends its process mid-call leaves the marker behind (2026-10-20:
  13 minutes held);
- it is younger than the longest a model call may run (`MOST_MINUTES`): one left by a process that died mid-call
  (a power loss) is never removed;
- its run is live (`running`, `queued`, `pending`), or it names no run (a probe, a diagnosis). Measured: ship-live
  paused both runs, but the paused stage's call kept its marker in a pool process that stayed alive, and the deploy
  would have waited its 30-minute cap while both runs sat paused. A paused or ended run's call is not waited for: its
  reply is thrown away, and the run starts that stage again on resume.

Usage: python - <gate> [--all | --say] [live run id ...]   (prints the count; `--all` waits for every run's calls,
when the run store could not be read; `--say` names the calls not waited for on stderr)
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

#: The longest a model call may run, in minutes; an older marker is a dead process's.
MOST_MINUTES = 40
#: How a call made outside any run is named (`call_gate.a_model_call`).
NO_RUN = "none"


def run_of(name: str) -> str:
    return name.partition("__")[0]


def process_of(name: str) -> str:
    return name.rpartition("__")[2].partition("-")[0]


def waited_for(markers: list[tuple[str, float, bool]], live_runs: set[str] | None) -> list[str]:
    """The markers a deploy waits for, from (name, age in seconds, its process still runs); `live_runs` None waits
    for every run's."""
    out = []
    for name, age, alive in markers:
        if not alive or age >= MOST_MINUTES * 60:
            continue
        run = run_of(name)
        if live_runs is not None and run not in ("", NO_RUN) and run not in live_runs:
            continue
        out.append(name)
    return out


def markers(gate: Path, now: float | None = None) -> list[tuple[str, float, bool]]:
    """(name, age in seconds, its process still runs) for each marker under `gate`/inflight."""
    now = time.time() if now is None else now
    found = []
    try:
        entries = list((gate / "inflight").iterdir())
    except OSError:
        return []
    for path in entries:
        try:
            age = now - path.stat().st_mtime
        except OSError:
            continue
        pid = process_of(path.name)
        found.append((path.name, age, pid.isdigit() and os.path.isdir(f"/proc/{pid}")))
    return found


def main(argv: list[str]) -> int:
    gate, rest = Path(argv[0]), argv[1:]
    say = "--say" in rest
    live = None if "--all" in rest else {a for a in rest if not a.startswith("--")}
    found = markers(gate)
    waiting = waited_for(found, live)
    if say:
        others = sorted({run_of(name) for name, age, alive in found
                         if alive and age < MOST_MINUTES * 60 and name not in waiting})
        if others:
            print(f"not waiting for the calls of runs that are not live (paused or ended): {', '.join(others)}",
                  file=sys.stderr)
    print(len(waiting))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
