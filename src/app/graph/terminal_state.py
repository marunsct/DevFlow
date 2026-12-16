"""The workspace must tell the truth after the run ends (Initiative J.6).

A failed run's workspace looked exactly like a released one: the product was
there, the suite was there, and nothing said "this did not ship". The database
knew and the artifacts did not - monitoring-handover §8.3 measured it, and a
`completed_with_gaps` status that lives only in the database is half an
honesty mechanism (J.4). Every terminal state but a clean release writes a
machine-readable marker into the workspace root, where any archive or
handover of the workspace carries it; a clean release clears it; the run's
status API reports what it says.

The marker is deliberately at the root and deliberately loud: it is for a
person or a script meeting the workspace cold, not for the graph. Nothing in
a later stage reads it to decide anything - the run is over when it is
written - so a stale marker can only mislead a human, and `clear` on a clean
release is what keeps it from doing even that.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.delivery_notes import ALL_NOTES, all_notes_page, capped, collapsed, pointer, sections
from app.observability.degraded import degraded

logger = logging.getLogger(__name__)

#: The marker file, in the workspace root.
MARKER = "NON-DELIVERABLE.json"
#: What a deliverable product's reader should know, in the same place.
NOTES = "DELIVERY-NOTES.json"
#: Every note, shown or not, as a page a person reads (Fable review 2026-12-16, C3).
EVERY_NOTE = ALL_NOTES


def _the_cap(root: Any, notes: list[str], blocking: list[str]) -> dict[str, Any]:
    """The notes a reader is shown (at most five, ranked; `app.delivery_notes.capped`) and, when some are not, the line
    naming the file that holds every note. Writes that file when there is any note; nothing is dropped from it."""
    page = all_notes_page(notes, blocking)
    if page:
        (Path(str(root)) / EVERY_NOTE).write_text(page, encoding="utf-8")
    split = capped(notes, blocking)
    more = pointer(len(split["filed"]))
    return {"shown": split["shown"] + ([more] if more else []), "not_shown": len(split["filed"]),
            **({"every_note": EVERY_NOTE} if page else {})}


def mark(
    root: Any, *, status: str, reason: str = "", stage: str = "", gaps: list[str] | None = None,
    notes: list[str] | None = None, fit: dict[str, Any] | None = None, partial: dict[str, Any] | None = None,
) -> None:
    """Write the non-deliverable marker. Never raises.

    A marker that cannot be written must not fail the terminal write it rides
    - that would lose the run's real error, which matters more than the sign
    on the door. `completion_gaps` holds what makes it non-deliverable; `notes`
    what a reader should know beside that (`app.completion_verdict`). `fit` is the brief's size against the measured
    envelope and `partial` what a failed run's accepted sprints still deliver (launch plan L3); each only when given.
    """
    try:
        _forget(root, NOTES)
        _forget(root, EVERY_NOTE)
        path = Path(str(root)) / MARKER
        listed = [str(note) for note in notes or []]
        held = [str(gap) for gap in gaps or []]
        path.write_text(
            json.dumps(
                {
                    "deliverable": False,
                    "status": str(status),
                    "reason": str(reason or ""),
                    "stage": str(stage or ""),
                    "completion_gaps": [str(gap) for gap in gaps or []],
                    "notes": collapsed([str(note) for note in notes or []]),
                    "sections": sections([str(note) for note in notes or []], [str(gap) for gap in gaps or []]),
                    **_the_cap(root, listed, held),
                    **({"fit": dict(fit)} if fit else {}),
                    **({"partial": dict(partial)} if partial else {}),
                    "at": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    except Exception as failure:  # noqa: BLE001 - the sign must never cost the run its error
        degraded("terminal_marker.write", failure)


def _forget(root: Any, name: str) -> None:
    path = Path(str(root)) / name
    if path.is_file():
        path.unlink()


def clear(root: Any, *, status: str = "completed", notes: list[str] | None = None,
          fit: dict[str, Any] | None = None) -> None:
    """Remove the marker: the product is deliverable. What a reader should still know goes in `NOTES`, with the
    brief's fit when it was past the envelope (launch plan L3). Never raises."""
    try:
        _forget(root, MARKER)
        _forget(root, NOTES)
        _forget(root, EVERY_NOTE)
        past = bool(fit and fit.get("notice"))
        if notes or past:
            (Path(str(root)) / NOTES).write_text(
                json.dumps(
                    {
                        "deliverable": True,
                        "status": str(status),
                        "notes": collapsed([str(note) for note in notes or []]),
                        "sections": sections([str(note) for note in notes or []]),
                        **_the_cap(root, [str(note) for note in notes or []], []),
                        **({"fit": dict(fit or {})} if past else {}),
                        "at": datetime.now(timezone.utc).isoformat(),
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
    except Exception:  # noqa: BLE001
        logger.warning("Could not clear the non-deliverable marker", exc_info=True)


def read(root: Any) -> dict[str, Any] | None:
    """The marker as written, or None.

    Absent, unreadable or malformed all answer None: the marker tells the
    truth about a run, and a broken marker telling something invented would
    be worse than silence.
    """
    try:
        path = Path(str(root or "")) / MARKER
        found = json.loads(path.read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else None
    except Exception:  # noqa: BLE001
        return None


__all__ = ["EVERY_NOTE", "MARKER", "NOTES", "clear", "mark", "read"]
