"""Services a test started with the harness's restart helper and never stopped are stopped after the command that ran it.

Measured on a run: the helper (`acceptance/service.cjs`) starts the project's `start.sh` in a process group of its own,
so that `stop()` can end the whole service; a test that failed before calling `stop()` left it running, owned by no one.
After a morning of runs 130 such services were alive in the worker, about 4 GB, and the worker's process was killed
with SIGKILL in the middle of a run. The helper marks every service it starts with `HARNESS_SERVICE_OF` (the project
folder); after each command, any such service whose parent is gone is stopped. Linux only (`/proc`); elsewhere nothing.

Every test and probe command the sandbox runs carries the same mark (`mark`), so what it starts carries it too. Measured
on a web run: one acceptance file's probe met its time limit, the sandbox killed the command's process group, and the
browser runner's own web server - started in a group of its own - lived on holding the product's port; every later run
of the suite ended in half a second with no test ("http://localhost:3000 is already used") and each fix of the sprint
was reverted for tests that never ran. Such an orphan's whole process group is stopped with it: the server a shell
started for the runner is in the shell's group, not orphaned until the shell has gone.
"""
from __future__ import annotations

import logging
import os
import signal
import time
from pathlib import Path

logger = logging.getLogger(__name__)

#: The environment variable the helper puts on every service it starts.
MARK = "HARNESS_SERVICE_OF"

#: How many times the process table is read again after stopping something: a child of a stopped process that was not
#: in its group is an orphan only once its parent has gone.
_MOST_PASSES = 4
#: Seconds for a stopped process to be gone, and its children handed to pid 1, before the table is read again.
_SETTLE_SECONDS = 0.1


def mark(repo_root: str | Path) -> dict[str, str]:
    """The environment that marks what a command starts as this workspace's, for `stop_strays`. Never raises."""
    try:
        return {MARK: str(Path(repo_root).resolve())}
    except (OSError, RuntimeError, ValueError):
        return {}


def _fields(stat: str) -> list[str]:
    # `pid (comm) state ppid pgrp ...` - the command can hold spaces and brackets, so read after the last ")".
    return stat.rsplit(")", 1)[1].split()


def _parent(stat: str) -> int:
    return int(_fields(stat)[1])


def _group(stat: str) -> int:
    return int(_fields(stat)[2])


def stop_strays(repo_root: str | Path, proc: Path = Path("/proc")) -> int:
    """Stop the orphaned services a command or the helper started under `repo_root`; how many. Never raises.

    Only a process that carries the mark of this workspace and whose parent is gone: one its command or its test still
    runs is kept.
    """
    try:
        base = str(Path(repo_root).resolve())
        marker = MARK.encode() + b"="
        stopped: set[int] = set()
        for _ in range(_MOST_PASSES):
            found = 0
            for entry in proc.iterdir():
                if not entry.name.isdigit() or int(entry.name) in stopped:
                    continue
                try:
                    environ = (entry / "environ").read_bytes().split(b"\0")
                    stat = (entry / "stat").read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                owner = next((item[len(marker):].decode(errors="replace") for item in environ if item.startswith(marker)), "")
                if not owner or not (owner == base or owner.startswith(base + os.sep)):
                    continue
                try:
                    if _parent(stat) != 1:
                        continue  # its command or its test is still running it
                    pid, group = int(entry.name), _group(stat)
                except (IndexError, ValueError):
                    continue
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    continue
                stopped.add(pid)
                found += 1
                if group == pid:
                    # It leads a group of its own (a service started detached): what it started there goes with it.
                    try:
                        os.killpg(group, signal.SIGKILL)
                    except OSError:
                        pass
            if not found:
                break
            time.sleep(_SETTLE_SECONDS)
        if stopped:
            logger.warning("Stopped %d service(s) a command or a test started and never stopped", len(stopped))
        return len(stopped)
    except Exception:  # noqa: BLE001 - a clean-up never fails a command
        logger.debug("Could not look for stray services", exc_info=True)
        return 0


__all__ = ["MARK", "mark", "stop_strays"]
