"""One effort name through a conversation, where the server holds reasoning to a budget (behind `ONE_EFFORT_NAME_A_CONVERSATION`).

A call that must answer without reasoning (`thinking.answering_without_reasoning`) is sent the least effort the
model's diagnosis measured ("none" or "low"), and, on a server measured to enforce a reasoning budget whose chat
template has no working thinking switch, a budget of 0 or 256 tokens as well (`reasoning_budget.off_budget`). Some
chat templates write the effort into the prompt's opening, so a conversation whose calls were sent "high" and then one
"low" is computed again from its first line. Measured on one self-hosted server: 62 such switches inside one
conversation recomputed 2.65M tokens (1.9% of all computed), while the budget those calls carried already held their
reasoning.

So, with the switch on and only where that budget is sent, such a call keeps the effort the conversation's other calls
were sent - in the same place (the request's field, `extra_body`, or the chat template's argument) - and the budget
does the holding. A server without a budget, a hosted API, and every other call are sent what they were.

Off in code until measured: a model asked "high" and held to 256 tokens may answer worse than one asked "low".
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
from typing import Any

from app.switches import declare_switch

logger = logging.getLogger(__name__)

NAME = "ONE_EFFORT_NAME_A_CONVERSATION"
#: The transcript record of an effort kept, once a run and stage, and its words (the firing signal).
RECORD_KIND = "effort_name_kept"
SAID = "effort name kept through the conversation"
#: The conversations whose effort is remembered, per process.
MOST_KEPT = 256

_FIELD = "reasoning_effort"
_KEPT: dict[tuple[str, str, str], tuple[str, str] | None] = {}
_NOTED: set[tuple[str, str]] = set()
_LOCK = threading.Lock()


class _OneEffort:
    """`ONE_EFFORT_NAME_A_CONVERSATION` as the switch registry reads one: off in code, off in the compose file."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("On a model server measured to enforce a reasoning budget, a call meant to answer without "
                   "reasoning keeps the effort name its conversation's other calls were sent and is held by its 0 or "
                   "256-token budget alone, so a chat template that writes the effort into the prompt's opening does "
                   "not compute the whole conversation again. Measured: 62 high-to-low changes inside one "
                   "conversation recomputed 2.65M tokens.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on(NAME, _OneEffort.ON_BY_DEFAULT)


one_effort_switch = _OneEffort()


def _conversation(payload: dict) -> str:
    """The conversation a request belongs to: its opening two messages."""
    opening = (payload.get("messages") or [])[:2]
    return hashlib.sha256(json.dumps(opening, default=str, sort_keys=True).encode("utf-8", "replace")).hexdigest()


def _effort(payload: dict) -> tuple[str, str] | None:
    """(where, effort) the request's effort is sent: the chat template's argument, `extra_body`, or the field."""
    extra = payload.get("extra_body") if isinstance(payload.get("extra_body"), dict) else {}
    template = extra.get("chat_template_kwargs") if isinstance(extra.get("chat_template_kwargs"), dict) else {}
    if template.get(_FIELD):
        return "template", str(template[_FIELD])
    if extra.get(_FIELD):
        return "extra", str(extra[_FIELD])
    if payload.get(_FIELD):
        return "field", str(payload[_FIELD])
    return None


def _set(payload: dict, effort: tuple[str, str] | None) -> None:
    """`payload` sent `effort` in its place, and no other."""
    payload.pop(_FIELD, None)
    extra = dict(payload.get("extra_body") or {}) if isinstance(payload.get("extra_body"), dict) else {}
    extra.pop(_FIELD, None)
    template = dict(extra.get("chat_template_kwargs") or {}) if isinstance(extra.get("chat_template_kwargs"), dict) else {}
    template.pop(_FIELD, None)
    if template or "chat_template_kwargs" in extra:
        extra["chat_template_kwargs"] = template
    if effort is not None:
        where, value = effort
        if where == "template":
            extra["chat_template_kwargs"] = {**template, _FIELD: value}
        elif where == "extra":
            extra[_FIELD] = value
        else:
            payload[_FIELD] = value
    payload["extra_body"] = extra


def with_the_effort_kept(payload: dict, server: tuple[str, str]) -> dict:
    """`payload` with its conversation's effort name, where the switch is on, `server` is measured to enforce a
    budget that turns reasoning off and this call carries it; else as it was, its effort remembered. Never raises."""
    try:
        if not one_effort_switch.enabled():
            return payload
        from app.models import reasoning_budget

        if reasoning_budget.off_budget(server) is None:
            return payload
        key = (str(server[0]), str(server[1]), _conversation(payload))
        extra = payload.get("extra_body") if isinstance(payload.get("extra_body"), dict) else {}
        if not reasoning_budget.is_off(extra):
            with _LOCK:
                _KEPT[key] = _effort(payload)
                while len(_KEPT) > MOST_KEPT:
                    _KEPT.pop(next(iter(_KEPT)))
            return payload
        with _LOCK:
            if key not in _KEPT:
                return payload
            kept = _KEPT[key]
        if _effort(payload) != kept:
            _set(payload, kept)
            _note(kept[1] if kept else "")
    except Exception:  # noqa: BLE001 - the request as it was
        logger.debug("Could not keep the conversation's effort name", exc_info=True)
    return payload


def _note(effort: str) -> None:
    """One transcript record a run and stage when an effort was kept. Never raises."""
    try:
        from app.observability.transcript import _run_id_from_config, _stage_from_config, record

        run, stage = _run_id_from_config(), _stage_from_config("")
        if not run:
            return
        with _LOCK:
            if (str(run), str(stage)) in _NOTED:
                return
            _NOTED.add((str(run), str(stage)))
        record(run, stage, RECORD_KIND, switch=NAME, effort=effort,
               message=f"{SAID} ({effort or 'none named'}); the reasoning budget holds the call")
    except Exception:  # noqa: BLE001
        logger.debug("Could not record the kept effort", exc_info=True)


__all__ = ["NAME", "RECORD_KIND", "SAID", "one_effort_switch", "with_the_effort_kept"]


declare_switch(
    "ONE_EFFORT_NAME_A_CONVERSATION", "Efficiency",
    reader="one_effort_switch",
    signal=SAID,
    record=RECORD_KIND,
    review_by="2027-02-15",
)
