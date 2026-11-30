"""A reply's edits to one file that parse only together are made as one edit, so none is refused half-done.

Measured over 80 runs: 18 had replies whose several `edit_artifact` calls to one file each left it unparseable on its
own - a renamed function and its callers, a decorator and the line under it - and the parse check, which runs on each
call alone, refused all of them (54 edits in 23 bursts; 8 in one reply of one suite writer). Applied in order they
parse. After each model reply, the edits to one file are applied in order to its text: when one of them alone would
not parse and all of them together do, the reply's calls to that file become one `edit_artifact` from the file's
whole text to the combined text. That call is checked as any other - who owns the file, whether it parses - so no
stage can leave a broken file, and edits that do not parse together are left as sent, to be refused as before.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

EDIT = "edit_artifact"


def _apply(text: str, find: str, replace: str) -> str | None:
    """`text` with its one `find` replaced; None when the passage is absent or not unique."""
    return text.replace(find, replace, 1) if find and text.count(find) == 1 else None


def combined(relative_path: str, text: str, edits: list[tuple[str, str]]) -> str | None:
    """The file after all `edits` in order, when one alone would not parse and together they do; else None."""
    from app.analysis.syntax_balance import structural_problem

    if structural_problem(relative_path, text):
        return None  # already broken: not this reply's doing, and not for this to judge
    if not any(structural_problem(relative_path, one) for find, replace in edits
               if (one := _apply(text, find, replace)) is not None):
        return None  # each parses alone: nothing to combine
    result: str | None = text
    for find, replace in edits:
        result = _apply(result, find, replace) if result is not None else None
    if result is None or result == text or structural_problem(relative_path, result):
        return None
    return result


def together(message: Any, repo_root: str | Path) -> Any | None:
    """A copy of the reply with each file's edits that parse only together made one; None when nothing changes."""
    calls = list(getattr(message, "tool_calls", None) or [])
    by_path: dict[str, list[int]] = {}
    for at, call in enumerate(calls):
        if call.get("name") == EDIT:
            path = str((call.get("args") or {}).get("relative_path") or "").strip()
            if path:
                by_path.setdefault(path, []).append(at)
    replaced: dict[int, dict] = {}
    dropped: set[int] = set()
    root = Path(repo_root)
    for path, positions in by_path.items():
        if len(positions) < 2:
            continue
        try:
            text = (root / path.lstrip("/")).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        edits = [(str(calls[i]["args"].get("find") or ""), str(calls[i]["args"].get("replace") or "")) for i in positions]
        result = combined(path, text, edits)
        if result is None:
            continue
        first = positions[0]
        replaced[first] = {**calls[first], "args": {"relative_path": path, "find": text, "replace": result}}
        dropped.update(positions[1:])
        logger.info("%d edits to %s parse only together; made one edit", len(positions), path)
    if not replaced:
        return None
    kept = [replaced.get(at, call) for at, call in enumerate(calls) if at not in dropped]
    return message.model_copy(update={"tool_calls": kept})


def one_of_each(message: Any) -> Any | None:
    """A copy of the reply with each repeated call - the same tool with the same arguments - kept once; None when
    nothing repeats.

    Measured on one run: an intake reply ran to its output cap as 1,316 tool calls, 1,314 of them `read_file("/")`;
    each was run and answered, and the next request carried every answer. A call repeated within one reply can only
    get the same answer.
    """
    import json

    calls = list(getattr(message, "tool_calls", None) or [])
    seen: set[str] = set()
    kept = []
    for call in calls:
        key = json.dumps([call.get("name"), call.get("args")], sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        kept.append(call)
    if len(kept) == len(calls):
        return None
    logger.warning("A reply repeated %d of its %d tool calls; each is run once", len(calls) - len(kept), len(calls))
    return message.model_copy(update={"tool_calls": kept})


def build_edits_together_middleware(repo_root: str | Path) -> Any:
    from langchain.agents.middleware import AgentMiddleware

    class EditsTogetherMiddleware(AgentMiddleware):
        def after_model(self, state: Any, runtime: Any = None) -> dict[str, Any] | None:
            # Never fails the stage: on any error the reply's calls go as they were sent.
            try:
                messages = list((state or {}).get("messages") or [])
                if not messages or getattr(messages[-1], "type", None) != "ai":
                    return None
                once = one_of_each(messages[-1])
                # A runaway reply's surplus is answered once, briefly, not run (`app.agents.reply_surplus`).
                from app.agents.reply_surplus import folded

                surplus = folded(once if once is not None else messages[-1], repo_root)
                if surplus is not None:
                    once = surplus[0]
                merged = together(once if once is not None else messages[-1], repo_root)
                if surplus is not None and merged is not None and surplus[1].tool_call_id not in {
                        call.get("id") for call in merged.tool_calls}:
                    merged = None  # the surplus answer's call must stay in the reply it answers
                result = merged if merged is not None else once
                if result is None:
                    return None
                return {"messages": [result, *([surplus[1]] if surplus is not None else [])]}
            except Exception:  # noqa: BLE001
                logger.debug("Could not combine a reply's edits", exc_info=True)
                return None

    return EditsTogetherMiddleware()


__all__ = ["build_edits_together_middleware", "combined", "one_of_each", "together"]
