"""Old messages rewritten less often on a model server with a large window (behind `FEWER_REWRITES_ON_A_LARGE_WINDOW`).

A stage's conversation is rewritten behind its kept tail as it grows: old calls' long arguments shortened and old long
results folded once the argument trigger (half the input ceiling) is reached, the boundary moving
`observation_folding.FOLD_STEP` messages at a time, and the whole summarised at the compaction trigger. Each rewrite
changes the request's opening, so the model server computes everything after it again. Measured on one self-hosted
server's request log: 476 follow-up calls (7%) rewrote six or more earlier messages and computed 10.0M tokens (21,000
each), while its decode speed did not depend on the context's length (100-107 tokens a second from 16K to 64K) and
each of its slots held 170,000 tokens against a configured window of 100,000.

So, with the switch on, a stage whose model is served by a self-hosted server that reports a slot of at least
`LARGE_SLOT_TOKENS` has its compaction built for twice the configured window (never more than the slot: the window is
held to what the server gives one request, `context_budget.context_window`) and its fold boundary moving twice as
many messages at a time. Only the compaction of that stage changes: every other budget keeps the configured window.
A hosted per-token API reports no slot and is not self-hosted, so it keeps today's values; so does a small slot.

Off in code until measured (owner's rule for changes to what a model reads): a longer conversation may read worse.
"""
from __future__ import annotations

import logging
import threading
from typing import Any, Mapping

from app.switches import declare_switch

logger = logging.getLogger(__name__)

NAME = "FEWER_REWRITES_ON_A_LARGE_WINDOW"
#: A slot at least this large is a large window: twice the default window leaves room in it.
LARGE_SLOT_TOKENS = 131_072
#: How much later the rewrites start and how many more messages each fold moves.
FACTOR = 2
#: The transcript record of the switch acting for a stage, and its words (the firing signal).
RECORD_KIND = "fewer_rewrites_on_a_large_window"
SAID = "old messages rewritten less often on a large window"

_NOTED: set[tuple[str, str]] = set()
_LOCK = threading.Lock()


class _FewerRewrites:
    """`FEWER_REWRITES_ON_A_LARGE_WINDOW` as the switch registry reads one: off in code, off in the compose file."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("On a self-hosted model server whose slots hold at least 131,072 tokens, a stage's conversation is "
                   "compacted as for twice the configured window (never past the slot) and its old results are folded "
                   "20 messages at a time instead of 10, so its earlier messages are rewritten less often. Hosted "
                   "APIs and small slots keep today's values. Measured: 7% of follow-up calls rewrote six or more "
                   "earlier messages and computed 21,000 tokens each.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on(NAME, _FewerRewrites.ON_BY_DEFAULT)


fewer_rewrites_switch = _FewerRewrites()


def _address(model: Any) -> str:
    served_by = getattr(model, "_served_by", None)
    if callable(served_by):
        try:
            return str(served_by()[0] or "")
        except Exception:  # noqa: BLE001 - where it was built for
            pass
    return str(getattr(model, "openai_api_base", "") or "")


def _same(one: str, other: str) -> bool:
    return one.strip().lower().rstrip("/") == other.strip().lower().rstrip("/")


def applies(model: Any) -> bool:
    """Whether `model`'s stage gets the larger window and fold step: the switch on, and its server self-hosted with a
    slot of at least `LARGE_SLOT_TOKENS` as the server itself reported. Never raises."""
    try:
        if model is None or not fewer_rewrites_switch.enabled():
            return False
        address = _address(model)
        from app.models.endpoints import is_self_hosted

        if not address or not is_self_hosted(address):
            return False
        from app.models import server_profile

        profile, read_for = server_profile.current(), server_profile.read_for()
        if profile is None or read_for is None or not _same(address, read_for[0]):
            return False
        return int(profile.slot_context or 0) >= LARGE_SLOT_TOKENS
    except Exception:  # noqa: BLE001 - today's values
        logger.debug("Could not tell whether the model's server has a large window", exc_info=True)
        return False


def widened(environment: Mapping[str, str] | None) -> dict[str, str]:
    """`environment` (the deployment's when None) with its window `FACTOR` times larger; the window is still held to
    the server's slot where it is read (`context_budget.context_window`)."""
    from app.agents.context_budget import _the_deployment_s, context_window

    out = dict(environment if environment is not None else _the_deployment_s())
    out["MODEL_CONTEXT_WINDOW"] = str(context_window(out) * FACTOR)
    return out


def fold_step() -> int:
    """The fold step of a stage this applies to."""
    from app.agents.observation_folding import FOLD_STEP

    return FOLD_STEP * FACTOR


def note(stage: str, window: int, step: int) -> None:
    """One transcript record a run and stage when the switch acted. Never raises."""
    try:
        from app.observability.transcript import _run_id_from_config, _stage_from_config, record

        run, where = _run_id_from_config(), _stage_from_config(stage)
        if not run:
            return
        with _LOCK:
            if (str(run), str(where)) in _NOTED:
                return
            _NOTED.add((str(run), str(where)))
        record(run, where, RECORD_KIND, switch=NAME, window=window, fold_step=step,
               message=f"{SAID}: compacted as for a {window:,}-token window, folded {step} messages at a time")
    except Exception:  # noqa: BLE001
        logger.debug("Could not record the larger window", exc_info=True)


__all__ = ["FACTOR", "LARGE_SLOT_TOKENS", "NAME", "RECORD_KIND", "SAID", "applies", "fewer_rewrites_switch",
           "fold_step", "note", "widened"]


declare_switch(
    "FEWER_REWRITES_ON_A_LARGE_WINDOW", "Context and cost",
    reader="fewer_rewrites_switch",
    signal=SAID,
    record=RECORD_KIND,
    review_by="2027-02-15",
)
