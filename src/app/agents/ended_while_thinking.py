"""A reply that ended by itself with nothing in it, no text and no tool call, is no answer (LF.2480).

Measured over 66 hours: 31 such replies of the stage that writes the acceptance suite, in 23 runs. Each had about 16,000
tokens of reasoning and then stopped. A reply with no tool call ends an agent's loop, so the stage was over; the graph's
reminder then asked for the closing report and forbade writing another file, and the stage reported that it had written
none. Two runs lost their first two rounds that way.

`settled_answer` already asks again after a reply cut off at its output limit while reasoning. This is the same loss
with another ending, so it is asked again in the same conversation too, with thinking off for that one reply. It does not
count towards thinking staying off for the rest of the stage: the stage was not out of room, it stopped one step early.
"""
from __future__ import annotations

from typing import Any

#: How a server says a reply ended by itself, not at its limit.
_ENDED_BY_ITSELF = frozenset({"stop", "end_turn"})
#: Such replies in a row, after which the stage ends as it did before.
MOST_IN_A_ROW = 2

NOTICE = (
    "Your previous reply ended with nothing in it: no text and no tool call. Whatever you worked out in it was not "
    "kept, and nothing you meant to write exists. The stage is not over and your tools are still yours. Take the next "
    "step now: the one tool call your work needs next - for a file you owe, the call that writes it - or your structured "
    "response, if the work is done. Do not plan all of it again, and do not report a file as written unless a tool call "
    "in this conversation wrote it."
)


def ended_while_thinking(message: Any) -> bool:
    """Whether this reply ended by itself with no text and no tool call."""
    if getattr(message, "type", None) != "ai":
        return False
    if str(getattr(message, "content", "") or "").strip():
        return False
    if getattr(message, "tool_calls", None) or getattr(message, "invalid_tool_calls", None):
        return False
    return any(isinstance(holder, dict) and str(holder.get("finish_reason") or holder.get("stop_reason") or "")
               in _ENDED_BY_ITSELF
               for holder in (getattr(message, "response_metadata", None), getattr(message, "additional_kwargs", None)))


def asked_again(messages: list[Any]) -> bool:
    """Whether the stage is asked for its next step after its newest reply: that one ended so, and no more than
    `MOST_IN_A_ROW` did in a row. What the harness adds after a reply (the workspace's state) is passed over."""
    in_a_row = 0
    for message in reversed(messages):
        kind = message.get("role") if isinstance(message, dict) else getattr(message, "type", None)
        if kind in ("human", "user", "system"):
            continue
        if not ended_while_thinking(message):
            break
        in_a_row += 1
    return 0 < in_a_row <= MOST_IN_A_ROW


__all__ = ["MOST_IN_A_ROW", "NOTICE", "asked_again", "ended_while_thinking"]
