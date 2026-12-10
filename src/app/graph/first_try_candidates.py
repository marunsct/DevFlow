"""Two candidate fixes on a defect's first try, in the model server's idle slots (deep review 2026-11-29 item 3, plan
3.4 `FIRST_TRY_CANDIDATES`, off until measured).

Measured before it, over 13 runs: first attempts fixed 23 of 63 (37%), a run used about 0.9 of its 2 slots, and a fix
visit that fixed was short (1.5 model minutes) while one that failed ran to its call budget (4.8). After a failed fix
the harness already asks candidate rewrites and keeps one its tests pass (`rewritten_fixes.fix_by_candidates`); the
first attempt went straight to the fixer's agent loop.

With the switch on, at a defect's first attempt, fixed alone:

- **only where its files are placed without asking**: the files its own evidence and its failure name
  (`rewritten_fixes.files_to_fix`), one or two of them (`localisation.MOST_FILES_UNASKED`); no localisation call;
- **only in idle slots**: `CANDIDATES` one-call rewrites, one call per file each, asked at once only when that many
  calls fit in the room this run has on the server without taking another live run's share
  (`candidate_fixes_when_stuck.idle_slots`, `call_gate.room_on`); else nothing is asked and the fixer goes as before;
- **each with its own seed** where the server takes one, so the two differ by more than the server's sampling;
- **each held to its own tests and the regression set** before it is kept (`candidate_fixes_when_stuck.Stuck.holds`):
  the first that passes both answers the attempt, measured once more as every fix is; one that fails its tests is put
  back; one whose own tests pass and that broke tests is kept for the defect's next attempt.

None passes: the fixer's agent loop takes the defect as before (or the single rewrite, in fast delivery). A defect with
no test of its own to choose by is not tried. One `RECORD_KIND` transcript record per such attempt (the switch's firing
signal); `loop.sh effects` reads it (`effects_lines`). Nothing here names a language, a framework or a runner.
"""

from __future__ import annotations

from typing import Any, Iterable

from app.switches import declare_switch, is_on

NAME = "FIRST_TRY_CANDIDATES"
#: `FIRST_TRY_CANDIDATES` set to on or off overrides this.
ON_BY_DEFAULT = False
#: Candidates asked on a first try.
CANDIDATES = 2
#: The transcript record of one first try's candidates, and its words (the switch's firing signal).
RECORD_KIND = "first_try_candidates"
SAID = "Two candidate fixes on a first try, each measured against its own tests and the regression set"


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


def width(files: Iterable[str] | None, idle: int | None = None) -> int:
    """How many candidates a first try is given now: `CANDIDATES`, or 0 when the switch is off, its files are none or
    more than the failure places without asking, or `CANDIDATES` times its files do not fit in the idle slots (`idle`,
    else `candidate_fixes_when_stuck.idle_slots`)."""
    if not enabled():
        return 0
    from app.graph.localisation import MOST_FILES_UNASKED

    placed = list(files or ())
    if not 1 <= len(placed) <= MOST_FILES_UNASKED:
        return 0
    if idle is None:
        from app.graph.candidate_fixes_when_stuck import idle_slots

        idle = idle_slots()
    return CANDIDATES if idle >= CANDIDATES * len(placed) else 0


def effects_lines(records: Iterable[Any]) -> list[str]:
    """`loop.sh effects`: first tries given candidates, candidates asked, tries answered by one, and candidates that
    passed their own tests and broke the regression set."""
    from app.graph.candidate_fixes_when_stuck import effects_lines as lines

    return lines(records, RECORD_KIND, "First tries given two candidate fixes held to the regression set")


__all__ = ["CANDIDATES", "NAME", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "effects_lines", "enabled", "width"]


declare_switch("FIRST_TRY_CANDIDATES", "Fix and reading speed", signal=SAID, record=RECORD_KIND, review_by="2027-01-15")
