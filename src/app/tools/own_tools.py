"""The harness's own checkers that run in the worker (a type checker, a parser): a few at once, each held to a heap.

A product's command runs in a container of its own with a limit. The checkers the harness runs on the product's files do
not: each is a child of the pool process that holds a run. Measured with three runs live: type checkers of 350 to 440 MB
each were among the largest processes when the worker grew by 2 GB in 20 seconds, and the kernel killed a pool process,
which took its run with it (M2.14).

So a checker starts only in one of a few places shared by every process of this container - as many as it has CPUs - with
a heap bounded to a share of the container's memory, and not at all when the container has no room for it. Its caller
already treats a check that cannot run as one that says nothing.
"""
from __future__ import annotations

import fcntl
import logging
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

logger = logging.getLogger(__name__)

#: The share of the container one checker's heap may take, and the least that is any use to one.
HEAP_SHARE = 1 / 8
LEAST_HEAP_BYTES = 512 * 1024**2
#: How often a waiting check looks for a free place.
LOOK_SECONDS = 0.1


class NoRoom(RuntimeError):
    """The check was not started: every place stayed taken, or the container has no memory for it."""


def _folder() -> Path:
    return Path(tempfile.gettempdir()) / f"harness-own-tools-{os.getuid()}"


@contextmanager
def _a_place(places: int, wait: float) -> Iterator[None]:
    """Hold one of `places` locks shared by every process here; `NoRoom` when none comes free within `wait` seconds."""
    folder = _folder()
    folder.mkdir(mode=0o700, exist_ok=True)
    until = time.monotonic() + wait
    while True:
        for number in range(places):
            handle = open(folder / f"{number}.lock", "a")  # noqa: SIM115 - held for the check's whole life
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                handle.close()
                continue
            try:
                yield
            finally:
                handle.close()  # which releases the lock
            return
        if time.monotonic() >= until:
            raise NoRoom(f"{places} checks are already running here")
        time.sleep(LOOK_SECONDS)


@contextmanager
def room_for_one(wait: float) -> Iterator[dict[str, str]]:
    """A place to run one checker in, and the environment to run it with. Raises `NoRoom` rather than start it in a
    container that is full."""
    from app.tools import resources

    state = resources.read_resource_state()
    heap = max(LEAST_HEAP_BYTES, int((state.memory_limit or 0) * HEAP_SHARE))
    with _a_place(max(1, state.cpus), wait):
        state = resources.read_resource_state()  # after the wait: what was free before it may not be now
        if state.headroom is not None and state.headroom < LEAST_HEAP_BYTES:
            logger.warning("A checker of the harness's own was not started: %s", state.describe())
            raise NoRoom(f"not enough memory is free for a checker ({state.describe()})")
        yield {**os.environ, "NODE_OPTIONS": f"--max-old-space-size={heap // 1024**2}"}


__all__ = ["NoRoom", "room_for_one"]
