"""The harness's notes on the workspace kept in the conversation, and only what changed added to them
(behind `NOTES_KEPT_IN_PLACE`).

Three notes end every call of a stage and are stored nowhere: the workspace listing, what the conversation already
holds (`workspace_digest`) and what changed since the project memory was taken (`project_memory`). The next call's
request holds the reply where the notes stood, so no request of a stage begins with the one before it, and the notes
are computed again on every call: measured on one server's request log, 1,460 tokens on average on each of about 6,200
follow-up calls a day.

With the switch on, a note is sent at the place in the conversation where it was first sent, in every later call, and
a later call adds to it only when there is something new:

- the listing: the entries that changed, came or went, once they do;
- what the conversation already holds: every `CALLS_BETWEEN` calls of the stage, what those calls added to it;
- the project memory's update: what changed since the last one.

A call with nothing new ends with the conversation itself, and its request begins with the whole request before it.

What was sent is remembered for the stage, not stored in its conversation, so nothing that counts or summarises the
conversation sees it. A note is kept only while everything before it is what it was: after a summary, or a result
folded before it, the notes from there on are left out and what they said is sent anew at the end.

Off in code until measured (owner's rule for changes to what a model reads): a note further up may be read less.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Callable
from typing import Any, NamedTuple

from app.switches import declare_switch

logger = logging.getLogger(__name__)

NAME = "NOTES_KEPT_IN_PLACE"
#: What the running stage's notes are remembered under (`stage_memory`).
PURPOSE = "notes kept in place"
#: Calls of the stage between two accounts of what its conversation already holds.
CALLS_BETWEEN = 8
#: The most a kind of note adds after its first; past it the notes start over, as one at the end.
MOST_ADDED_CHARACTERS = 12_000
#: How an update to the listing opens; also the switch's firing signal.
LISTING_UPDATE = "[Workspace update] Since the workspace listing above, on disk:"
#: Said under the whole listing.
CHANGES_COME_BELOW = "This listing stays here; what changes on disk after it is named below, where it changed."
#: What an update to the listing ends with.
THIS_IS_REFERENCE = "This is reference, not a new request."
THE_REST_STANDS = f"Every other entry of the listing is as it was. {THIS_IS_REFERENCE}"
#: What a listing says of a workspace without code (`workspace_digest`), and what is said once that is over.
NOTHING_BUILT = ("No application code has been written yet", "Nothing has been built yet")
NOW_BUILT = "The workspace now holds application code: what the listing above says of none being there is over."


class _KeptInPlace:
    """`NOTES_KEPT_IN_PLACE` as the switch registry reads one: off in code, off in the compose file."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("The notes the harness ends every call with - the workspace listing, what the conversation already "
                   "holds and what changed since the project memory was taken - stay in the conversation where they "
                   "were first sent, and a later call adds only what changed. Each request then begins with the whole "
                   "one before it, which a model server need not compute again. Measured: the notes averaged 1,460 "
                   "tokens and were computed again on each of about 6,200 follow-up calls a day.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on(NAME, _KeptInPlace.ON_BY_DEFAULT)


kept_in_place_switch = _KeptInPlace()


class SentNote(dict):
    """A note as a message of the request, told apart from the conversation's own messages."""


class Note(NamedTuple):
    """A note as it was sent: after how many messages of the conversation and which, its text, and what it told."""

    place: int
    before: str
    text: str
    state: Any


def _get(message: Any, key: str) -> Any:
    return message.get(key) if isinstance(message, dict) else getattr(message, key, None)


def _is_a_result(message: Any) -> bool:
    return "tool" in (_get(message, "type"), _get(message, "role"))


def opening_digests(messages: list[Any]) -> list[str]:
    """For each count of messages from 0 on, a digest of that many: equal only for the same messages."""
    hashed, out = hashlib.sha256(), [""]
    for message in messages:
        hashed.update(json.dumps([
            _get(message, "type") or _get(message, "role"), _get(message, "content"),
            [(c.get("id"), c.get("name"), c.get("args")) for c in (_get(message, "tool_calls") or [])
             if isinstance(c, dict)],
            _get(message, "tool_call_id"),
        ], default=str, sort_keys=True).encode("utf-8", "replace"))
        out.append(hashed.hexdigest())
    return out


def _without_notes(messages: list[Any]) -> list[Any]:
    return [m for m in messages if not isinstance(m, SentNote)]


def _put_in(messages: list[Any], kept: list[Note]) -> list[Any]:
    """`messages` with each kept note at its place, after the notes of another kind that stand there."""
    due = list(kept)
    out: list[Any] = []
    passed = 0
    for message in messages:
        if not isinstance(message, SentNote):
            while due and due[0].place <= passed:
                out.append(SentNote(role="user", content=due.pop(0).text))
            passed += 1
        out.append(message)
    return [*out, *(SentNote(role="user", content=note.text) for note in due)]


def with_notes(messages: list[Any], kind: str, own: dict,
               new: Callable[[Any], tuple[str, Any] | None]) -> list[Any]:
    """`messages` with the notes of `kind` sent before, each where it was, and at the end what `new` adds now.

    `new` is given what the last kept note told the model (None when none is kept) and answers (text, what the model
    knows with it), or None when there is nothing to add. `own` holds the notes outside a graph run. A call made again
    with the same messages is sent the same notes. The notes of another kind in `messages` count for nothing here.
    """
    from app.agents.stage_memory import store

    slot = store(PURPOSE, own)
    conversation = _without_notes(messages)
    openings = opening_digests(conversation)
    kept: list[Note] = []
    for note in slot.get(kind) or []:
        if note.place >= len(openings) or openings[note.place] != note.before:
            break
        if note.place < len(conversation) and _is_a_result(conversation[note.place]):
            break  # between a call and its result no message may stand
        kept.append(note)
    if not (kept and kept[-1].place == len(conversation)):
        added = new(kept[-1].state if kept else None)
        if added is not None and sum(len(note.text) for note in kept[1:]) + len(added[0]) > MOST_ADDED_CHARACTERS:
            # The notes would fill the conversation: said once more in one, and the older ones left out.
            kept, added = [], new(None)
        if added is not None:
            kept.append(Note(len(conversation), openings[-1], *added))
    slot[kind] = kept
    return _put_in(messages, kept) if kept else messages


#: A listing's entry opens with exactly two spaces, its name and what follows it in brackets.
_ENTRY = re.compile(r"^  (?! )(.+?) \((?:\d[\d,]* lines|large|[^)]*binary[^)]*)\)")


def entries(listing: str) -> dict[str, str]:
    """The listing's entries by file name, each with the lines under it."""
    found: dict[str, list[str]] = {}
    name = None
    for line in listing.split("\n"):
        opened = _ENTRY.match(line)
        if opened:
            name = opened.group(1)
            found[name] = [line]
        elif name is not None and line.startswith("   "):
            found[name].append(line)
        else:
            name = None
    return {name: "\n".join(lines) for name, lines in found.items()}


def _where_the_code_goes(listing: str) -> str:
    """The listing's line on the project's directory (`workspace_digest`); "" when it has none."""
    return next((line for line in listing.split("\n") if line.startswith("  This run's project directory is ")), "")


def listing_note(listing: str, exists: Callable[[str], bool]) -> Callable[[Any], tuple[str, Any] | None]:
    """What a call adds for the workspace listing: `listing` whole when none is kept above, else what changed.

    An entry the listing no longer names is said gone only when `exists` says so: a listing names the first files of a
    large workspace, and one more can push another out of it."""

    def new(told: dict[str, Any] | None) -> tuple[str, dict[str, Any]] | None:
        if not listing:
            return None
        now, place = entries(listing), _where_the_code_goes(listing)
        unbuilt = any(said in listing for said in NOTHING_BUILT)
        if told is None:
            return f"{listing}\n{CHANGES_COME_BELOW}", {"entries": now, "place": place, "unbuilt": unbuilt}
        before = told["entries"]
        said = [text for name, text in now.items() if before.get(name) != text]
        gone = [name for name in before if name not in now and not exists(name)]
        if gone:
            said.append("No longer there: " + ", ".join(gone))
        if place and place != told["place"]:
            said.append(place)
        if told["unbuilt"] and not unbuilt:
            said.append(NOW_BUILT)
        if not said:
            return None
        # An entry pushed out of a long listing may have changed unseen, so nothing is said of the rest.
        rest = THE_REST_STANDS if all(name in now or name in gone for name in before) else THIS_IS_REFERENCE
        knows = {name: text for name, text in {**before, **now}.items() if name not in gone}
        return ("\n".join([LISTING_UPDATE, *said, rest]),
                {"entries": knows, "place": place or told["place"], "unbuilt": told["unbuilt"] and unbuilt})

    return new


def known_note(known: Callable[[int], str], calls: int) -> Callable[[Any], tuple[str, Any] | None]:
    """What a call adds for what the conversation already holds: every `CALLS_BETWEEN` calls, what they added.

    `known(n)` says what the calls after call `n` added or changed; "" for nothing."""

    def new(told_at: int | None) -> tuple[str, int] | None:
        since = int(told_at or 0)
        if calls - since < CALLS_BETWEEN:
            return None
        said = known(since)
        if not said:
            return None
        earlier = f"calls {since + 1} to {calls}; the note above names what came before them" if since else \
            f"your calls up to call {calls}"
        return f"{said}\n(Counted over {earlier}. What you did after call {calls} stands below.)", calls

    return new


__all__ = ["CALLS_BETWEEN", "CHANGES_COME_BELOW", "LISTING_UPDATE", "MOST_ADDED_CHARACTERS", "NAME", "NOTHING_BUILT",
           "NOW_BUILT", "Note", "PURPOSE", "SentNote", "THE_REST_STANDS", "THIS_IS_REFERENCE", "entries",
           "kept_in_place_switch", "known_note", "listing_note", "opening_digests", "with_notes"]


declare_switch(
    "NOTES_KEPT_IN_PLACE", "Context and cost",
    reader="kept_in_place_switch",
    signal=LISTING_UPDATE,
    review_by="2027-02-15",
)
