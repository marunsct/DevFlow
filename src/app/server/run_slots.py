"""How many runs go at once, sized from the slots the model server reports (the serving review of 2026-12-21, item 1,
LF.2326).

`MAX_CONCURRENT_RUNS` is one number kept by hand. Measured over 17.5 hours on a server of two cards with four slots
each, six runs at once kept 5.2 of its 8 slots busy on average, and both cards were full for 1.4 of those hours: the
number sat below what the server serves. The slots are what `app.models.server_profile.read` finds, whatever the
engine: what the server publishes (a `/props` body's `total_slots`, a model list's `parallel`, summed behind a
balancer), else what the operator declared for the default endpoint (`MODEL_SERVER_SLOTS`, LF.2332).

The rule, with `RUNS_SIZED_FROM_SERVER_SLOTS` on (group "Efficiency", off until measured):

- `MAX_CONCURRENT_RUNS` set by hand always wins, above or below the server's slots, and the server is not asked;
- else one run per slot the default endpoint (the settings' address and model) reports;
- held to the worker's pool (`CELERY_CONCURRENCY`) where this process knows it: a run dispatched past the pool waits
  in the broker looking started, the contention the limit exists to prevent;
- a hosted API (an Anthropic or Gemini provider), a server that does not answer, and one that names no slots with
  none declared keep today's value: no limit.

The limit is global while a run's model pin may point elsewhere; it is sized from the default endpoint, the one the
runs on this host share. One reading per `CACHE_SECONDS` and address, whatever it found, so a start is not a request
to the server. More runs at once means more conversations the server holds at once; a server that evicts its cache
under that load is a reason to leave this off.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Callable

from app.models import server_profile
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

SWITCH = "RUNS_SIZED_FROM_SERVER_SLOTS"

#: Off in code like every switch; the compose file and the admin page decide.
ON_BY_DEFAULT = False

#: What the admin page says this switch does.
explanation = ("With no MAX_CONCURRENT_RUNS set, as many runs go at once as the model server reports slots for "
               "(summed behind a balancer), or as MODEL_SERVER_SLOTS declares where the server does not say, held to "
               "the worker's pool. A hosted API, or a server with no slots said or declared, keeps no limit, as "
               "before. A hand-set MAX_CONCURRENT_RUNS always wins.")

#: What the harness records in a run's transcript when the run was let in under a limit from the server's slots.
SAID = "Runs at once sized from the model server's slots"
#: The transcript record of it.
RECORD_KIND = "runs_sized_from_server_slots"

#: How long one reading of the server's slots is used, found or not.
CACHE_SECONDS = 300.0

#: Providers that are hosted APIs: no server of the owner's to read, and a rate limit of their own.
HOSTED = server_profile.HOSTED_PROVIDERS

_LOCK = threading.Lock()
#: (address, model, provider) -> (when read on the monotonic clock, the slots it reported or None).
_READ: dict[tuple[str, str, str], tuple[float, int | None]] = {}


def enabled() -> bool:
    return is_on(SWITCH, ON_BY_DEFAULT)


def server_slots(*, clock: Callable[[], float] = time.monotonic, settings: Any = None) -> int | None:
    """The slots the default endpoint reports or the operator declared for it, or None (hosted, no answer, none
    named). Cached; never raises."""
    try:
        if settings is None:
            from app.models import _runtime_settings

            settings = _runtime_settings()
        provider = str(getattr(settings, "llm_provider", "") or "").strip().lower()
        address = str(getattr(settings, "openai_base_url", "") or "").strip()
        model = str(getattr(settings, "model_name", "") or "")
    except Exception:  # noqa: BLE001 - without settings the server cannot be found; today's limit stands
        logger.debug("Could not read the settings to size runs at once", exc_info=True)
        return None
    if provider in HOSTED or not address:
        return None
    key = (address, model, provider)
    now = clock()
    with _LOCK:
        hit = _READ.get(key)
        if hit is not None and now - hit[0] < CACHE_SECONDS:
            return hit[1]
    slots: int | None = None
    try:
        profile = server_profile.read(address, str(getattr(settings, "openai_api_key", "") or ""), model,
                                      settings=settings)
        found = getattr(profile, "slots", None)
        slots = found if isinstance(found, int) and not isinstance(found, bool) and found > 0 else None
    except Exception:  # noqa: BLE001 - a server that cannot be read leaves today's limit
        logger.debug("Could not read the model server's slots", exc_info=True)
    with _LOCK:
        _READ[key] = (now, slots)
    return slots


def _worker_pool() -> int:
    """The worker's pool size (`CELERY_CONCURRENCY`) where this process is told it; 0 when not."""
    raw = str(os.environ.get("CELERY_CONCURRENCY") or "").strip()
    try:
        return max(0, int(raw)) if raw else 0
    except ValueError:
        return 0


def limit() -> int:
    """Runs at once from the server's slots, held to the worker's pool; 0 (no limit) when off or the server does not
    say. The caller has checked that no `MAX_CONCURRENT_RUNS` is set."""
    if not enabled():
        return 0
    slots = server_slots()
    if not slots:
        return 0
    pool = _worker_pool()
    return min(slots, pool) if pool else slots


def note(run_id: str, runs: int) -> None:
    """Record in the run's transcript that it was let in under `runs` at once from the server's slots. Never raises."""
    try:
        from app.observability.transcript import record

        record(run_id, "-", RECORD_KIND, message=f"{SAID}: at most {runs} at once", runs=runs)
    except Exception:  # noqa: BLE001 - the run goes on unrecorded
        logger.debug("Could not record the runs-at-once limit", exc_info=True)


__all__ = ["CACHE_SECONDS", "HOSTED", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "SWITCH", "enabled", "explanation",
           "limit", "note", "server_slots"]


declare_switch("RUNS_SIZED_FROM_SERVER_SLOTS", "Efficiency", signal=SAID, record=RECORD_KIND, review_by="2027-01-31")
