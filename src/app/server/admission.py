"""Whether a run may be given work now: one check for a start, a resume and the boot sweep's resumes.

Measured over one week of six runs at a time: about ten small runs and four medium runs were decided by the platform,
not the product. Workers were killed for memory in the Docker VM - the place the harness and every command's container
run, which had 1.15 GB available of 10 GB with no run live - while the host beside it had 60 GB free; and one run was
queued for hours on a worker whose pool had stopped growing, its new processes hanging before they reported up. Both
times the start was accepted and nothing said why the run did not move. What kept the week going was an operator's
script in a scratch folder: start only with 1.5 GB available in the VM.

So a run is admitted only when:

- **memory is available where its commands run**, read from the kernel this process runs on: inside a container that
  is the Docker VM's memory (the sealed command containers run on the same engine), on a host without one the host's.
  It refuses only when two readings, `ADMISSION_READING_GAP_SECONDS` apart (default 5), are both under the floor: one low sample is a burst
  (measured: four single-sample dips that each recovered within thirty seconds). The floor is
  `ADMISSION_MEMORY_FLOOR_MB` (default 1536; 0 turns the check off);
- **a worker pool process answers**: a no-op job sent to the pool is run by a free process within
  `ADMISSION_POOL_SECONDS` (default 20; 0 turns the check off). A pool whose processes are all busy, or whose new
  processes hang at start, does not answer it; the worker's own health check (a ping of its parent process) passed on
  exactly such a pool.

A reading that cannot be taken refuses nothing: this stops a run certain to stall, never one that might work. A refusal
names what was short, so a start, a resume or the boot sweep says why it held a run.
"""
from __future__ import annotations

import logging
import os
import time
from typing import Callable

logger = logging.getLogger(__name__)

DEFAULT_MEMORY_FLOOR_MB = 1536
DEFAULT_POOL_SECONDS = 20.0
#: Between the two memory readings.
READING_GAP_SECONDS = 5.0
#: Every refusal's text starts with this, so a sweep can tell "not now" from "never".
REFUSAL_PREFIX = "Not admitted now:"
MEMINFO = "/proc/meminfo"


def _number(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name) or default)
    except ValueError:
        logger.warning("%s is not a number; %s is used", name, default)
        return default


def memory_floor_mb() -> int:
    return int(_number("ADMISSION_MEMORY_FLOOR_MB", DEFAULT_MEMORY_FLOOR_MB))


def pool_seconds() -> float:
    return _number("ADMISSION_POOL_SECONDS", DEFAULT_POOL_SECONDS)


def available_mb(meminfo: str) -> int | None:
    """`MemAvailable` of a /proc/meminfo text, in MB; None when it gives none."""
    for line in meminfo.splitlines():
        if line.startswith("MemAvailable:"):
            try:
                return int(line.split()[1]) // 1024
            except (IndexError, ValueError):
                return None
    return None


def read_memory_mb() -> int | None:
    """MB available to new work on the kernel this process (and every command's container) runs on."""
    try:
        with open(MEMINFO, encoding="utf-8") as handle:
            return available_mb(handle.read())
    except OSError:
        return None


def a_pool_process_answers(seconds: float) -> bool | None:
    """Whether a free worker pool process runs a no-op job within `seconds`; None when the pool cannot be asked."""
    try:
        from app.server.tasks import admission_ping
    except Exception:  # noqa: BLE001 - no task module, no pool to ask
        return None
    try:
        sent = admission_ping.apply_async(expires=seconds)
    except Exception:  # noqa: BLE001 - a broker that does not take the job is the dispatch's to report
        logger.warning("The admission check could not send its job to the worker pool", exc_info=True)
        return None
    try:
        sent.get(timeout=seconds, disable_sync_subtasks=False)
        return True
    except Exception as error:  # noqa: BLE001 - a timeout is the answer; anything else is "cannot say"
        if type(error).__name__ == "TimeoutError":
            return False
        logger.warning("The admission check's job did not report back", exc_info=True)
        return None
    finally:
        try:
            sent.forget()
        except Exception:  # noqa: BLE001 - a result left behind expires by itself
            pass


def decide(memory_mb: list[int | None], floor_mb: int, pool_answered: bool | None, pool_wait: float) -> str:
    """The refusal for these readings, or "" to admit. Memory refuses only when every reading is known and under the
    floor; the pool only when it was asked and did not answer."""
    known = [reading for reading in memory_mb if reading is not None]
    if floor_mb > 0 and memory_mb and len(known) == len(memory_mb) and all(reading < floor_mb for reading in known):
        shown = " and ".join(f"{reading} MB" for reading in known)
        return (f"{REFUSAL_PREFIX} the machine where commands run has {shown} available on {len(known)} readings, "
                f"under the {floor_mb} MB floor (ADMISSION_MEMORY_FLOOR_MB). Wait for runs to finish, or free memory.")
    if pool_answered is False:
        return (f"{REFUSAL_PREFIX} no worker pool process answered within {pool_wait:.0f} s: every process is busy, or "
                "new ones hang at start (the worker's log says which). Wait for a run to finish, or restart the worker.")
    return ""


def refusal(*, read_memory: Callable[[], int | None] | None = None,
            ask_the_pool: Callable[[float], bool | None] | None = None,
            sleep: Callable[[float], None] = time.sleep) -> str:
    """Take the readings and decide: "" to admit, else why not. A second memory reading is taken only after a low
    first one."""
    read_memory = read_memory or read_memory_mb
    ask_the_pool = ask_the_pool or a_pool_process_answers
    floor = memory_floor_mb()
    readings: list[int | None] = []
    if floor > 0:
        readings.append(read_memory())
        if readings[0] is not None and readings[0] < floor:
            sleep(_number("ADMISSION_READING_GAP_SECONDS", READING_GAP_SECONDS))
            readings.append(read_memory())
    wait = pool_seconds()
    answered = None
    if not decide(readings, floor, None, wait) and wait > 0:
        answered = ask_the_pool(wait)
    return decide(readings, floor, answered, wait)


def is_a_refusal(error: BaseException) -> bool:
    """Whether `error` is this check's "not now"."""
    return str(error).startswith(REFUSAL_PREFIX)


__all__ = [
    "DEFAULT_MEMORY_FLOOR_MB",
    "DEFAULT_POOL_SECONDS",
    "REFUSAL_PREFIX",
    "a_pool_process_answers",
    "available_mb",
    "decide",
    "is_a_refusal",
    "read_memory_mb",
    "refusal",
]
