"""Model calls made outside an agent loop, recorded as the run's own.

Fast delivery drafts files and rewrites fixes with one model call each, in a
thread pool, and those calls carried no callbacks: measured on one gate run,
61 drafted files and every rewrite were missing from the transcript, the cost
and the activity stream, so the run's KPIs counted 16 build calls and "neither
model nor tool busy" 40% of the time; and a pool thread does not inherit the
caller's context, so even the call gate named their run "none".

Such a call also names the helper that makes it, so the server's prompt cache
is kept for that helper from one call to the next (`session_header`, LF.2456).
"""
from __future__ import annotations

import contextvars
import logging
import sys
from typing import Any, Callable, Iterable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")
R = TypeVar("R")


def config_for_this_run(stage: str, helper: str = "") -> dict[str, Any]:
    """`invoke`'s keyword arguments to record a direct call as this run's: `{"config": ...}`, or {} outside a run.

    `helper`: what the call is for, by a name that is the same at every such call; the calling module's by default. Two
    kinds of call in one module each give their own, since each is a prompt of its own to the server's cache."""
    try:
        from app.observability.log_context import _TASK_RUN, _from_the_graph
        from app.server.agent_stream import build_activity_callbacks

        run, here = _from_the_graph()
        run = run or _TASK_RUN.get()
        if not run:
            return {}
        callbacks = build_activity_callbacks(str(run), str(here or stage))
        name = helper or str(sys._getframe(1).f_globals.get("__name__") or "").rsplit(".", 1)[-1]
        return {"config": {"callbacks": callbacks, "metadata": _with_the_helper(name)}} if callbacks else {}
    except Exception:  # noqa: BLE001 - a record must never cost the call
        logger.debug("Could not build the callbacks for a direct model call", exc_info=True)
        return {}


def _with_the_helper(name: str) -> dict[str, Any]:
    """The running graph's metadata, which a call's own would replace, with the helper's name added."""
    from app.models.session_header import HELPER_KEY

    try:
        from langgraph.config import get_config

        around = dict((get_config() or {}).get("metadata") or {})
    except Exception:  # noqa: BLE001 - outside a graph run there is none
        around = {}
    return {**around, HELPER_KEY: name}


def mapped_in_this_context(pool: Any, function: Callable[[T], R], items: Iterable[T]) -> list[R]:
    """`pool.map(function, items)`, each call run in a copy of the caller's context.

    One copy per call, taken here in the caller's thread: a context cannot be
    entered by two threads at once. Each call is a part of its own for a
    balancer in front of several model servers (`session_header`, LF.1576):
    side-by-side calls of one run and stage shared one session, and the
    balancer queued them all on one server while the other sat idle.
    """
    from app.models.session_header import as_a_part_of_its_own

    jobs = [(contextvars.copy_context(), item) for item in items]
    return list(pool.map(lambda job: job[0].run(as_a_part_of_its_own, function, job[1]), jobs))


__all__ = ["config_for_this_run", "mapped_in_this_context"]
