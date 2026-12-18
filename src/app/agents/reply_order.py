"""The calls of one reply that change the workspace keep the reply's order against each other.

The tool node runs every call of a reply at the same time. Writes are held to one at a time by the repository's
mutation lock (`app.tools.repository._MUTATION_LOCK`) and commands to one at a time per workspace by the sandbox's
(`app.tools.sandbox._the_lock_for`), but those are two different locks: a write and a command of one reply ran
together, in whichever order the threads reached them. Measured over twelve runs, ten replies held a write and a
command together - an edit and the test run meant to check it - and in the samples opened the command's result was
logged before the write's, so the tests ran on the file as it was before the edit.

So, within one reply:

- a command waits for the writes and the commands sent before it;
- a write waits for the commands sent before it.

Everything else is left as it was: reads run at once, writes beside writes run at once (the mutation lock already
applies them one at a time, and `app.agents.line_batches` numbers their line edits), and a reply with no command in
it is not touched. Nothing is held across replies, stages or workspaces: the order is the reply's own, so another
stage working beside this one is never stalled by it.

A call the tool node never runs - refused before it reached this middleware, or already answered (an approval
rejected) - is waited for only `NOT_STARTED_AFTER` seconds, so a later call is never held for good by a call that
will not come. A call that has started is waited for until it ends, however long: running the command before the
write it was sent after is exactly what this is here to stop.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from typing import Any, Callable

logger = logging.getLogger(__name__)

#: The tools that change a file in the workspace.
WRITES = frozenset({"write_artifact", "edit_artifact", "replace_lines", "replace_approved_lines", "delete_artifact",
                    "move_artifact", "write_file", "edit_file"})
#: The tools that run a command in the workspace.
COMMANDS = frozenset({"run_terminal_command", "run_validation"})

#: Seconds a call waits for an earlier one that has not reached this middleware. The calls of one reply are sent to
#: the tool node together, so one that will run starts within moments; past this it is taken not to be coming.
NOT_STARTED_AFTER = 5.0

#: Replies remembered at once. A reply's calls all run within one tool step, so only the latest few can still be in
#: flight; this is a bound, not a cache.
_REMEMBERED = 64


class _Reply:
    """Which of one reply's ordered calls have reached this middleware, and which have ended."""

    def __init__(self) -> None:
        self.changed = threading.Condition()
        self.started: set[str] = set()
        self.finished: set[str] = set()


_REPLIES: OrderedDict[str, _Reply] = OrderedDict()
_REPLIES_LOCK = threading.Lock()


def _reply_for(key: str) -> _Reply:
    with _REPLIES_LOCK:
        reply = _REPLIES.get(key)
        if reply is None:
            reply = _REPLIES[key] = _Reply()
            while len(_REPLIES) > _REMEMBERED:
                _REPLIES.popitem(last=False)
        return reply


def _messages(state: Any) -> list[Any]:
    if isinstance(state, dict):
        return list(state.get("messages") or [])
    return list(getattr(state, "messages", None) or [])


def _calls_of(message: Any) -> list[dict]:
    calls = getattr(message, "tool_calls", None)
    if calls is None and isinstance(message, dict):
        calls = message.get("tool_calls")
    return [c for c in (calls or []) if isinstance(c, dict)]


def _answered(messages: list[Any]) -> set[str]:
    """The call ids that already have a result in the state: those calls will not run in this step."""
    return {str(getattr(m, "tool_call_id", "") or "") for m in messages if getattr(m, "tool_call_id", None)}


def _ordered_calls(state: Any, call_id: str) -> list[tuple[str, str]]:
    """(id, kind) of the writes and commands of the reply that made this call, in the reply's order."""
    messages = _messages(state)
    for message in reversed(messages):
        calls = _calls_of(message)
        if any(c.get("id") == call_id for c in calls):
            answered = _answered(messages)
            return [
                (str(c.get("id") or ""), "command" if c.get("name") in COMMANDS else "write")
                for c in calls
                if c.get("name") in WRITES | COMMANDS and (c.get("id") == call_id or c.get("id") not in answered)
            ]
    return []


def _to_wait_for(calls: list[tuple[str, str]], call_id: str) -> list[str]:
    """The earlier calls this one must follow: every write and command before a command, every command before a
    write."""
    ids = [each for each, _ in calls]
    if call_id not in ids:
        return []
    position = ids.index(call_id)
    mine = calls[position][1]
    return [each for each, kind in calls[:position] if mine == "command" or kind == "command"]


def _wait(reply: _Reply, earlier: list[str]) -> float:
    """Wait until every earlier call has ended, or has not started within `NOT_STARTED_AFTER`. Returns the seconds
    waited."""
    began = time.monotonic()
    give_up_on_the_absent = began + NOT_STARTED_AFTER
    with reply.changed:
        while True:
            now = time.monotonic()
            running = [each for each in earlier if each in reply.started and each not in reply.finished]
            absent = [each for each in earlier if each not in reply.started]
            if not running and (not absent or now >= give_up_on_the_absent):
                return now - began
            reply.changed.wait(timeout=max(0.01, give_up_on_the_absent - now) if absent and not running else 1.0)


def build_reply_order_middleware() -> Any:
    """Middleware that holds a reply's writes and commands to the reply's order against each other."""
    from langchain.agents.middleware import AgentMiddleware

    class ReplyOrderMiddleware(AgentMiddleware):
        """A command after the writes sent before it; a write after the commands sent before it."""

        name = "ReplyOrderMiddleware"

        def wrap_tool_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
            call = getattr(request, "tool_call", None)
            if not isinstance(call, dict) or call.get("name") not in WRITES | COMMANDS:
                return handler(request)
            call_id = str(call.get("id") or "")
            calls = _ordered_calls(getattr(request, "state", None), call_id)
            if len(calls) < 2 or not any(kind == "command" for _, kind in calls):
                return handler(request)

            # Keyed by the calls themselves, which are unique, rather than by the reply's message id, which a
            # checkpoint or a model server may leave empty.
            reply = _reply_for(",".join(each for each, _ in calls))
            with reply.changed:
                reply.started.add(call_id)
                reply.changed.notify_all()
            try:
                earlier = _to_wait_for(calls, call_id)
                if earlier:
                    waited = _wait(reply, earlier)
                    if waited >= 0.05:
                        logger.info("%s waited %.1f s for the %d call(s) sent before it in the same reply",
                                    call.get("name"), waited, len(earlier))
                return handler(request)
            finally:
                with reply.changed:
                    reply.finished.add(call_id)
                    reply.changed.notify_all()

    return ReplyOrderMiddleware()


__all__ = ["COMMANDS", "NOT_STARTED_AFTER", "WRITES", "build_reply_order_middleware"]
