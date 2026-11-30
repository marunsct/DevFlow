"""A runaway reply's surplus calls are answered once, briefly, instead of each in full (LF.1829-LF.1831).

Measured on one run: an architecture review's single reply carried 202 calls, 201 of them `read_file` on one 58-line
specification, paging `offset` 0, 100, 200 ... 20000. Every one was run; each was answered with the 438-character
pointer to the project memory, and the next request grew from about 4,600 characters to about 139,000 (59,148 input
tokens, 89 seconds). The guards that count pointers and refusals look between model calls, so none could act inside
the one reply; the calls were all different, so the repeat check (`edits_together.one_of_each`) kept them all.

Measured over 222,803 stored replies before choosing any bound: replies with calls carried 1 call in 88%, 2-7 in 11%,
and at most 37 when they were sound (an acceptance author's 37 edits); only three went past that - 202, 491 and 1,316
calls. On one file in one reply, sound replies made at most 10 `read_file` windows (a review paging a long
specification), 13 `grep` patterns and 16 edits. So:

- of one reply's reads of one file whose window starts past the file's end, the first is run (it says how long the
  file is) and the rest are surplus - a window past the end can only come back empty;
- a looking tool's calls on one file or folder past `MOST_LOOKS_AT_ONE_TARGET` (twice the measured 13) are surplus;
- a reply's calls on files past `MOST_FILE_CALLS_IN_A_REPLY` (well above the measured 37) are surplus.

Only calls that name a file or folder are judged: a reply's answer and its commands go as sent. The surplus is taken
out of the reply; the first of it stays and is answered with one short refusal naming what was not run, so the next
request carries one line, not hundreds. The refusal opens as a refused read does, so the ladders that count refused
reads (`settled_answer`) count it.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: A looking tool's calls on one file or folder in one reply before the rest are surplus (measured at most 13).
MOST_LOOKS_AT_ONE_TARGET = 24
#: A reply's calls on files or folders before the rest are surplus (measured at most 37 in a sound reply).
MOST_FILE_CALLS_IN_A_REPLY = 64

#: The tools that only look; their surplus on one target is decided here. The writing tools are bounded only by the
#: reply's total: sound replies made up to 16 edits of one file.
_LOOKING_TOOLS = frozenset({"read_file", "read_repository_file", "grep", "glob", "ls", "look_at_page"})
_READ_TOOLS = frozenset({"read_file", "read_repository_file"})
_TARGET_ARGUMENTS = ("file_path", "relative_path", "path")

#: How a read that started past its file's end is answered: by `read_file` (deepagents) and `read_repository_file`.
PAST_THE_END = re.compile(r"Line offset \d+ exceeds file length \(\d+ lines\)|has \d+ lines, so line \d+ is past the end")
#: The words every surplus answer carries, for the guards that count answers that brought nothing back.
SURPLUS_SAID = "more calls of your last reply were not run"


def _target(call: dict) -> str:
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    for name in _TARGET_ARGUMENTS:
        value = args.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip().lstrip("/") or "/"
    return ""


def _start(call: dict) -> int | None:
    """The 0-based line a read starts at; None when it is not a read or names no start."""
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    try:
        if call.get("name") == "read_file":
            return int(args.get("offset") or 0)
        if call.get("name") == "read_repository_file":
            return int(args.get("start_line") or 1) - 1
    except (TypeError, ValueError):
        return None
    return None


def _lines_in(repo_root: Path, target: str, known: dict[str, int | None]) -> int | None:
    if target not in known:
        try:
            path = (repo_root / target).resolve()
            inside = path.is_relative_to(repo_root.resolve())
            known[target] = len(path.read_text(encoding="utf-8").splitlines()) if inside and path.is_file() else None
        except (OSError, UnicodeDecodeError, ValueError):
            known[target] = None
    return known[target]


def surplus_of(calls: list[dict], repo_root: str | Path) -> dict[int, str]:
    """The positions of `calls` that are surplus, each with why: `past_end`, `one_target` or `reply`."""
    root = Path(repo_root)
    lines: dict[str, int | None] = {}
    past_end_seen: set[str] = set()
    on_target: dict[tuple[str, str], int] = {}
    on_files = 0
    surplus: dict[int, str] = {}
    for at, call in enumerate(calls):
        target = _target(call)
        if not target:
            continue
        name = str(call.get("name") or "")
        if name in _READ_TOOLS:
            start, total = _start(call), _lines_in(root, target, lines)
            if start is not None and total is not None and start >= total:
                if target in past_end_seen:
                    surplus[at] = "past_end"
                    continue
                past_end_seen.add(target)
        if name in _LOOKING_TOOLS:
            key = (name, target)
            on_target[key] = on_target.get(key, 0) + 1
            if on_target[key] > MOST_LOOKS_AT_ONE_TARGET:
                surplus[at] = "one_target"
                continue
        on_files += 1
        if on_files > MOST_FILE_CALLS_IN_A_REPLY:
            surplus[at] = "reply"
    return surplus


def _said(calls: list[dict], surplus: dict[int, str], repo_root: Path) -> str:
    """The one answer to a reply's surplus: how many calls were not run, on what, and why."""
    from app.agents.workspace_backend import READ_REFUSED_MARKER

    lines: dict[str, int | None] = {}
    groups: dict[tuple[str, str, str], list[int]] = {}
    for at, why in surplus.items():
        call = calls[at]
        groups.setdefault((why, str(call.get("name") or ""), _target(call)), []).append(at)
    parts = []
    for (why, name, target), positions in groups.items():
        if why == "past_end":
            starts = [s for s in (_start(calls[at]) for at in positions) if s is not None]
            parts.append(f"{len(positions)} `{name}` of `{target}` starting past its end (it has "
                         f"{_lines_in(repo_root, target, lines)} lines; asked from line {min(starts) + 1} to "
                         f"{max(starts) + 1})")
        elif why == "one_target":
            parts.append(f"{len(positions)} `{name}` of `{target}` past the first {MOST_LOOKS_AT_ONE_TARGET} on it")
        else:
            parts.append(f"{len(positions)} `{name}` of `{target}`")
    reading = any(str(calls[at].get("name") or "") in _READ_TOOLS for at in surplus)
    opening = f"{READ_REFUSED_MARKER} or run these" if reading else "Refusing to run these"
    shown = "; ".join(parts[:6]) + (f"; and {len(parts) - 6} more groups" if len(parts) > 6 else "")
    beyond = (f" (a reply gets at most {MOST_FILE_CALLS_IN_A_REPLY} calls on files)"
              if any(why == "reply" for why in surplus.values()) else "")
    return (f"{opening}: {len(surplus)} {SURPLUS_SAID}{beyond}, and nothing came back for them - {shown}. "
            "The reply's other calls were run and answered. Use what they gave; ask in a later reply only for "
            "what you still lack, a few calls at a time.")


def folded(message: Any, repo_root: str | Path) -> tuple[Any, Any] | None:
    """(the reply with its surplus taken out but the first of it, that call's one answer); None when none is surplus."""
    from langchain_core.messages import ToolMessage

    calls = list(getattr(message, "tool_calls", None) or [])
    surplus = surplus_of(calls, repo_root)
    if not surplus:
        return None
    first = min(surplus)
    kept = [call for at, call in enumerate(calls) if at not in surplus or at == first]
    answer = ToolMessage(content=_said(calls, surplus, Path(repo_root)), tool_call_id=calls[first].get("id") or "",
                         name=str(calls[first].get("name") or ""), status="error")
    logger.warning("A reply of %d calls carried %d surplus calls; answered once, not run", len(calls), len(surplus))
    _recorded(answer, len(calls), len(surplus))
    return message.model_copy(update={"tool_calls": kept}), answer


def _recorded(answer: Any, calls: int, surplus: int) -> None:
    """The answer in the transcript as the tool result it stands for, so the audits read it with the rest. Never
    raises."""
    try:
        from app.models.model_pin import current_run_id
        from app.observability.transcript import _stage_from_config, record

        record(current_run_id() or None, str(_stage_from_config("") or ""), "tool_result", tool=answer.name,
               call_id=answer.tool_call_id, content=answer.content, status="error", reply_calls=calls,
               surplus=surplus)
    except Exception:  # noqa: BLE001 - a record never fails a reply
        logger.debug("Could not record a reply's surplus answer", exc_info=True)


__all__ = ["MOST_FILE_CALLS_IN_A_REPLY", "MOST_LOOKS_AT_ONE_TARGET", "PAST_THE_END", "SURPLUS_SAID", "folded",
           "surplus_of"]
