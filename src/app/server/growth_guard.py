"""A pool process that grows without end fails its own stage, and says what it was doing (M2.5).

Measured with six runs live: one pool process grew from 0.6 GB to 3.2 GB in 8 seconds, the container reached its limit,
and the kernel chose what to kill. Nothing recorded what had been allocating, so the cause was never found.

Each pool process watches its own resident memory, twice a second. Past a share of the container's memory that no run
comes near, it writes every thread's stack to the log and raises `GrewTooLarge` in the threads that run the workflow:
the stage fails with a reason, and the other runs keep their memory. Service threads (heartbeats) are
daemons and are left alone.

`GrewTooLarge` is no `Exception`: the harness's many checks that "never raise" catch every one of those, and swallowed
the stop each time (LF.2567). It becomes an ordinary failure once, where the stage ends (`fails_its_stage`).
"""
from __future__ import annotations

import ctypes
import functools
import inspect
import logging
import os
import sys
import threading
import time
import traceback
from pathlib import Path
from types import FrameType
from typing import Any, Callable

logger = logging.getLogger(__name__)

#: The share of the container's memory one pool process may hold.
MOST_SHARE = 1 / 3
LOOK_SECONDS = 0.5
#: Where this application's own code is.
_THE_APPLICATION = str(Path(__file__).resolve().parent.parent) + os.sep
#: After it acted, how much more growth makes it act again: a process's memory does not always shrink.
AGAIN_AT = 1.25


class GrewTooLarge(BaseException):
    """This process passed what one run may hold of the container's memory."""

    def __init__(self, *args: object) -> None:
        super().__init__(*(args or ("This run's process grew past what one run may hold of the container's memory, so "
                                    "the stage was stopped; the log names what each thread was doing.",)))


def fails_its_stage(action: Any) -> Any:
    """A workflow node's `action`, its thread's stop handed on as the `MemoryError` the workflow reports as any failure."""
    if not inspect.isfunction(action) or inspect.iscoroutinefunction(action):
        return action

    @functools.wraps(action)
    def node(*args: Any, **kwargs: Any) -> Any:
        try:
            return action(*args, **kwargs)
        except GrewTooLarge as stopped:
            raise MemoryError(str(stopped)) from stopped

    return node


def resident_bytes() -> int:
    """This process's resident memory; 0 when it cannot be read."""
    try:
        return int(Path("/proc/self/statm").read_text(encoding="ascii").split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError):
        return 0


def _works_for_a_run(frame: FrameType | None) -> bool:
    """Whether this application's code is on the stack: an idle pool thread has none, and nothing of it to stop."""
    while frame is not None:
        if frame.f_code.co_filename.startswith(_THE_APPLICATION):
            return True
        frame = frame.f_back
    return False


def stop_the_work(held: int, bound: int) -> list[str]:
    """Log every thread's stack and raise `GrewTooLarge` in each that works for a run; the names of those threads.

    The main thread waits on the stages' threads, so it is stopped only when no other works: a stage that fails is
    reported by the workflow, and a workflow that is cut off is not."""
    stacks = sys._current_frames()  # noqa: SLF001 - the documented way to read other threads' stacks
    working = []
    for thread in threading.enumerate():
        frame = stacks.get(thread.ident or 0)
        if frame is None or thread is threading.current_thread():
            continue
        logger.error("This process holds %d MB, past the %d MB one run may: thread %s was at\n%s", held // 1024**2,
                     bound // 1024**2, thread.name, "".join(traceback.format_stack(frame)[-12:]))
        if not thread.daemon and _works_for_a_run(frame):
            working.append(thread)
    others = [thread for thread in working if thread is not threading.main_thread()]
    for thread in others or working:
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(thread.ident or 0), ctypes.py_object(GrewTooLarge))
    return [thread.name for thread in others or working]


def watch(bound: int, *, read: Callable[[], int] = resident_bytes, act: Callable[[int, int], object] = stop_the_work,
          sleep: Callable[[float], None] = time.sleep, looks: int | None = None) -> None:
    """Look at this process's memory every half second and act when it passes `bound`; for ever unless `looks` is given."""
    acts_at = bound
    while looks is None or looks > 0:
        looks = None if looks is None else looks - 1
        held = read()
        if held > acts_at:
            act(held, bound)
            acts_at = int(held * AGAIN_AT)
        elif held < bound:
            acts_at = bound
        sleep(LOOK_SECONDS)


def start() -> None:
    """Watch this process from now on, on a daemon thread. Never raises; nothing where the limit cannot be read."""
    try:
        from app.tools.resources import read_resource_state

        limit = read_resource_state().memory_limit
        if limit:
            threading.Thread(target=watch, args=(int(limit * MOST_SHARE),), name="growth-guard", daemon=True).start()
    except Exception:  # noqa: BLE001 - a worker without the guard still takes runs
        logger.warning("Could not start the memory guard of this process", exc_info=True)


__all__ = ["GrewTooLarge", "fails_its_stage", "start", "stop_the_work", "watch"]
