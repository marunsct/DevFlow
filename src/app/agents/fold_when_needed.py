"""Old messages left as they were sent until the conversation nears its summary (behind
`OLD_MESSAGES_FOLDED_WHEN_NEEDED`).

Behind its kept tail a conversation is shortened as it grows: from half the input ceiling on
(`ContextBudget.truncate_args_trigger_tokens`), old calls' long arguments and old long results are cut, ten messages
further at a time (`observation_folding.boundary`). Each step rewrites messages near the start of the request, and a
model server that keeps what it read of a request's opening computes everything after the first rewritten message
again: measured on one server's log, 476 follow-up calls a day (7%) rewrote six or more earlier messages and computed
21,000 tokens each.

Shortening is there to keep the conversation out of the summary, so with the switch on it is done when that is near:
once the request reaches `NEAR` of what it is summarised at, everything old is shortened in one rewrite, and what was
shortened stays so until it is near again. The summary's own rules are unchanged, and it comes no sooner: whatever
could be shortened has been by then.

The place reached is remembered for the stage (`stage_memory`) with a digest of the messages before it, so a new or
summarised conversation starts over. A conversation resumed where nothing of it is remembered is shortened as without
the switch, once, since what the last request left out is not known.

Off in code until measured (owner's rule for changes to what a model reads): old results stay whole for longer.
"""
from __future__ import annotations

import logging
import threading
from typing import Any

from app.switches import declare_switch

logger = logging.getLogger(__name__)

NAME = "OLD_MESSAGES_FOLDED_WHEN_NEEDED"
#: What the running stage's place is remembered under (`stage_memory`).
PURPOSE = "fold when needed"
#: The share of the summary's trigger, or of the room a request has, at which old messages are shortened.
NEAR = 0.9
#: The transcript record of the switch holding a rewrite back, and its words (the firing signal).
RECORD_KIND = "old_messages_folded_when_needed"
SAID = "old messages left as sent until the summary is near"

_NOTED: set[tuple[str, str]] = set()
_LOCK = threading.Lock()


class _WhenNeeded:
    """`OLD_MESSAGES_FOLDED_WHEN_NEEDED` as the switch registry reads one: off in code, off in the compose file."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A stage's old tool results and long arguments are shortened in one rewrite when its conversation "
                   "nears its summary, instead of ten messages at a time from half the window on, so the opening of "
                   "its requests changes less often and a model server need not compute it again. Measured: 7% of "
                   "follow-up calls rewrote six or more earlier messages and computed 21,000 tokens each.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on(NAME, _WhenNeeded.ON_BY_DEFAULT)


when_needed_switch = _WhenNeeded()


def _slot(own: dict) -> dict:
    from app.agents.stage_memory import store

    return store(PURPOSE, own)


def _digest(messages: list[Any]) -> str:
    from app.agents.notes_in_place import opening_digests

    return opening_digests(messages)[-1]


def _to_the_last_reply(messages: list[Any]) -> int:
    return max((i + 1 for i, m in enumerate(messages) if getattr(m, "type", None) == "ai"), default=0)


def is_remembered(messages: list[Any], own: dict) -> bool:
    """Whether an earlier call of this conversation is remembered, as this one is from now on.

    Asked on every call. What a stage remembers is this process's, so a conversation resumed by another has none; a
    place lost that way must not read as nothing shortened yet, or the next request would hold everything again."""
    slot, opening = _slot(own), _digest(messages[:1])
    if slot.get("conversation") == opening:
        return True
    slot.clear()
    slot["conversation"] = opening
    return False


def held(messages: list[Any], own: dict) -> tuple[int, int | None]:
    """How many of `messages` from the start were shortened before and still are, and how many were when the last
    reply was given, if that was before the latest rewrite; (0, None) for another conversation."""
    slot = _slot(own)
    place = int(slot.get("place") or 0)
    if not 0 < place <= len(messages) or _digest(messages[:place]) != slot.get("before"):
        return 0, None
    return place, slot.get("from") if slot.get("reply") == _to_the_last_reply(messages) else None


def reached(messages: list[Any], place: int, own: dict, was: int | None = None) -> None:
    """Remember that the first `place` of `messages` are shortened from now on, and `was` until this rewrite."""
    _slot(own).update({"place": place, "before": _digest(messages[:place]), "from": was,
                       "reply": _to_the_last_reply(messages)})


def note(messages: int, tokens: int) -> None:
    """One transcript record a run and stage when a rewrite was held back. Never raises."""
    try:
        from app.observability.transcript import _run_id_from_config, _stage_from_config, record

        run, where = _run_id_from_config(), _stage_from_config("")
        if not run:
            return
        with _LOCK:
            if (str(run), str(where)) in _NOTED:
                return
            _NOTED.add((str(run), str(where)))
        record(run, where, RECORD_KIND, switch=NAME, messages=messages, tokens=tokens,
               message=f"{SAID}: {messages} older messages not rewritten at {tokens:,} tokens")
    except Exception:  # noqa: BLE001
        logger.debug("Could not record a rewrite held back", exc_info=True)


__all__ = ["NAME", "NEAR", "PURPOSE", "RECORD_KIND", "SAID", "held", "is_remembered", "note", "reached", "when_needed_switch"]


declare_switch(
    "OLD_MESSAGES_FOLDED_WHEN_NEEDED", "Context and cost",
    reader="when_needed_switch",
    signal=SAID,
    record=RECORD_KIND,
    review_by="2027-02-15",
)
