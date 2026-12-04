"""How a stage's reads were decided while reading was withheld, and how its writes at the call budget went (TR.2, TR.6).

One transcript record per event, read by `loop.sh effects` (`effects_lines`). Records only: nothing here changes what a
stage is offered, refused or told.

- `read_while_withheld`: a read made while the stage's reading was withheld, and how it was decided: refused because
  the project memory holds the file whole, because the same lines are still in the conversation, because the request
  quotes the document whole, because another rule withheld the read tool whole on that call, or because this stage
  visit already ran those lines (or that file its most times) while reading was withheld (LF.1577); or run (LF.1517),
  or run because the file changed since this stage last saw it (LF.1851).
- `write_at_the_budget`: a write made on the calls the budget keeps for the answer: run on a last call (LF.1519), or
  refused because only the answer was left.
"""
from __future__ import annotations

import logging
from collections import Counter

logger = logging.getLogger(__name__)

READ_KIND = "read_while_withheld"
WRITE_KIND = "write_at_the_budget"

#: How a read made while reading was withheld was decided.
HELD_WHOLE = "held whole"
IN_THE_CONVERSATION = "still in the conversation"
QUOTED_WHOLE = "document quoted whole"
WITHHELD_WHOLE = "withheld whole by another rule"
ALREADY_READ = "already read this stage"
RAN = "ran"
#: Run although reading was withheld: the file on disk is not the version the stage last saw (LF.1851).
CHANGED_SINCE_SEEN = "changed since this stage saw it"
#: Run although reading was withheld whole: the request did not hold its lines, and more than the answer was left
#: (LF.2040).
RAN_NOT_HELD = "ran though withheld whole: not held"
READ_REFUSALS = (HELD_WHOLE, IN_THE_CONVERSATION, QUOTED_WHOLE, WITHHELD_WHOLE, ALREADY_READ)

#: How a write on the budget's last calls went.
REFUSED = "refused"

#: What a call's budget left it, as `settled_answer` records it beside its withheld tools.
LAST_CALLS = "last calls"
ANSWER_ONLY = "answer only"


def _noted(kind: str, **fields: object) -> None:
    try:
        from app.observability.transcript import _run_id_from_config, _stage_from_config, record

        record(_run_id_from_config(), _stage_from_config(""), kind, **fields)
    except Exception:  # noqa: BLE001 - a record must never fail the call it describes
        logger.debug("Could not record %s", kind, exc_info=True)


def noted_read(how: str, path: str, tool: str = "read_file") -> None:
    """One `read_while_withheld` record. Never raises."""
    _noted(READ_KIND, how=how, path=path, tool=tool)


def noted_write(outcome: str, tool: str, path: str = "") -> None:
    """One `write_at_the_budget` record. Never raises."""
    _noted(WRITE_KIND, outcome=outcome, tool=tool, path=path)


def effects_lines(records: list[dict]) -> list[str]:
    """TR.2 and TR.6 for `loop.sh effects`: reads made while reading was withheld, refused by class against run; writes
    at the call budget, refused against run on a last call."""
    reads = Counter(str(r.get("how") or "") for r in records if isinstance(r, dict) and r.get("kind") == READ_KIND)
    writes = Counter(str(r.get("outcome") or "") for r in records if isinstance(r, dict) and r.get("kind") == WRITE_KIND)
    lines = []
    label = "LF.1517 reads while reading was withheld"
    if reads:
        refused = sum(reads[how] for how in READ_REFUSALS)
        lines.append(f"  {sum(reads.values()):>4}  {label}: {reads[RAN]} ran, {refused} refused ("
                     + ", ".join(f"{how} {reads[how]}" for how in READ_REFUSALS) + ")"
                     + (f"; {reads[CHANGED_SINCE_SEEN]} run because the file {CHANGED_SINCE_SEEN} (LF.1851)"
                        if reads[CHANGED_SINCE_SEEN] else "")
                     + (f"; {reads[RAN_NOT_HELD]} run though withheld whole, the request not holding them (LF.2040)"
                        if reads[RAN_NOT_HELD] else ""))
    else:
        lines.append(f"     -  {label}: not reached")
    lines.extend(not_held_lines(records))
    label = "LF.1519 writes on the calls the budget keeps for the answer"
    if writes:
        lines.append(f"  {sum(writes.values()):>4}  {label}: {writes[RAN]} run on a last call, "
                     f"{writes[REFUSED]} refused at the call budget")
    else:
        lines.append(f"     -  {label}: not reached")
    return lines


#: The tools a read's refusal comes back from: the read tools, and a command that only reads.
_READING_TOOLS = frozenset({"read_file", "read_repository_file", "run_terminal_command"})


def not_held_lines(records: list[dict]) -> list[str]:
    """A standing figure (LF.2042): reads refused although the request did not hold their text, counted from the
    refusals' own words in the run's tool results, so a stored transcript gives it too. Refused whole saying the
    request does not hold the lines (`settled_answer.NOT_HELD`), of every read refused whole; refused as already run
    this visit after a summary took them out; and, apart, those refused at the visit's bounds (by design).

    Measured by hand in the external review verification of 2026-12-04: 86 of 142 reads refused whole over 60 runs
    were of text the request did not hold. Since LF.2040 only a stage left nothing but its answer is refused so.
    """
    from app.agents.reads_once_while_withheld import NOT_GIVEN_AGAIN, THE_MOST_A_STAGE_IS_GIVEN, THE_MOST_ONE_FILE_IS_GIVEN
    from app.agents.settled_answer import NOT_HELD, WITHHELD_AT_THIS_POINT
    from app.agents.shell_reads import WITHHELD_WHOLE_REFUSAL

    a_command_reading = WITHHELD_WHOLE_REFUSAL.split("{path}", 1)[0]
    whole = not_held = again = bounds = 0
    for record in records:
        if not isinstance(record, dict) or record.get("kind") != "tool_result":
            continue
        tool = str(record.get("tool") or "")
        said = str(record.get("content") or "")
        if tool not in _READING_TOOLS or not said.startswith("Refusing"):
            continue
        if WITHHELD_AT_THIS_POINT in said and (tool != "run_terminal_command" or said.startswith(a_command_reading)):
            whole += 1
            not_held += NOT_HELD in said
        elif NOT_GIVEN_AGAIN in said:
            again += 1
        elif THE_MOST_ONE_FILE_IS_GIVEN in said or THE_MOST_A_STAGE_IS_GIVEN in said:
            bounds += 1
    label = "LF.2042 reads refused though the request did not hold their text"
    if not (whole or again or bounds):
        return [f"     -  {label}: not reached"]
    return [f"  {not_held + again:>4}  {label}: {not_held} of {whole} reads refused whole, {again} already run this "
            f"visit (a summary took them out); {bounds} more at the visit's bounds"]


__all__ = [
    "ALREADY_READ", "ANSWER_ONLY", "CHANGED_SINCE_SEEN", "RAN_NOT_HELD", "not_held_lines", "HELD_WHOLE", "IN_THE_CONVERSATION", "LAST_CALLS", "QUOTED_WHOLE", "RAN", "READ_KIND",
    "READ_REFUSALS", "REFUSED", "WITHHELD_WHOLE", "WRITE_KIND", "effects_lines", "noted_read", "noted_write",
]
