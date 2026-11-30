"""A file changed since this stage last saw it is read again, even while reading is withheld (LF.1851).

Reading is withheld when a stage's reads stop teaching it anything: whole ("Use what this conversation already
holds"), or file by file, where a read is refused because its lines are still in the conversation or were already
read in this visit, "and the file has not been written since". Both took the stage's own copy of a file as the file.
In parallel mode it is not: a stage working alongside edits the same file, and the copy the conversation holds is old.

Measured on a parallel run: a database builder edited `main.py`, a backend builder beside it edited the file twice
more, and the database builder's next read was refused as withheld. Its edit, sent from its old copy, was then told
"the file changed after you last read it - 'specialist_backend_1', a stage working alongside you, changed it since.
Read the file again" - and the read was refused again. Four refused calls and four failed edits, each answer
contradicting the other. Across 250 stored transcripts, 19 refused reads in 11 runs were of a file another stage had
written since the reader last saw it (Python, Go, JavaScript, TypeScript and CSS files), a lower bound: a command's
or the harness's rewrite of a file is not in a transcript's writes.

So a read of a file whose bytes on disk differ from the version this stage last read or wrote
(`seen_content.changed_since_seen`) runs, whatever withheld reading: the stage has not seen what it asks for. The
read that runs records the new version as seen, so the next read of the unchanged file is decided as before; it
gets no more reads than there are changes. Not on the calls the budget keeps for the answer, where a read would
take a write's or the answer's place.
"""
from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def _text_on_disk(repo_root: str | Path, path: str) -> str | None:
    """The file's whole text in the workspace, or None when it is not a text file there."""
    from app.agents.workspace_paths import the_same_place

    relative = the_same_place(path)
    if not repo_root or not relative:
        return None
    root = Path(repo_root).resolve()
    target = (root / relative).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    try:
        return target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _at_the_budget_s_end() -> bool:
    """Whether the latest call's budget left only its last calls or the answer (`withheld_records`)."""
    from app.agents import withheld_records
    from app.agents.stage_memory import store

    return str(store("withheld tools", {}).get("budget") or "") in (withheld_records.LAST_CALLS,
                                                                    withheld_records.ANSWER_ONLY)


def changed_since_this_stage_saw_it(repo_root: str | Path, path: str) -> bool:
    """Whether a read of `path` is to run although reading is withheld: the file on disk is not the version this stage
    last read or wrote, and the call budget is not at its end. Never raises."""
    try:
        text = _text_on_disk(repo_root, path)
        if text is None:
            return False
        from app.tools.seen_content import changed_since_seen

        return changed_since_seen(path, text) and not _at_the_budget_s_end()
    except Exception:  # noqa: BLE001 - then the read is decided as before
        logger.debug("Could not tell whether %s changed since this stage saw it", path, exc_info=True)
        return False


def seen_now(repo_root: str | Path, path: str) -> None:
    """Record the file as it is now as seen by this stage, for a read answered here rather than by the read tool."""
    try:
        text = _text_on_disk(repo_root, path)
        if text is not None:
            from app.tools.seen_content import remember

            remember(path, text)
    except Exception:  # noqa: BLE001 - bookkeeping never fails a read
        logger.debug("Could not record %s as seen", path, exc_info=True)


__all__ = ["changed_since_this_stage_saw_it", "seen_now"]
