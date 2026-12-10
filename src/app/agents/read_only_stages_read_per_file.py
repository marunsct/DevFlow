"""A stage that only reads, with thinking off for the rest of it, has its reads decided file by file (LF.1762).

Behind `READS_PER_FILE_IN_READ_ONLY_STAGES`, off until measured.

Measured over the 32 stored runs of 11-26 to 11-29: the planning lead's replies made with no reasoning re-read a file
they had already read in the visit in 187 of 319 reads (59%), and 200 of the lead's 217 reads repeated word for word
came from them; replies that reasoned re-read in 24 of 162 (15%). In one run the lead made 50 calls in 22 minutes,
reading the same five files up to 8 times each, until it planned. Thinking goes off for the rest of a planning stage
after two replies reasoned to their cap (`SALVAGED_PLANNING_THINKING_OFF`, and the lost-reply rule across visits).
For a stage that writes, that point offers only what acts and decides each read against what the conversation holds
(LF.1421, LF.1527), with a bound on a visit's reads (LF.1577). A stage that only reads - the lead, the scrum master, a
reviewer - was left with every tool: `worked_out.acting_tools_only` has nothing to keep for it, so nothing was decided
and it read on.

With the switch on, such a stage keeps its read tools, and from the point thinking stays off for the rest of it its
reads are decided file by file as a writing stage's are: lines the conversation or the project memory holds are
refused with where their text is, a first read runs, each file's lines run once a visit and a visit's reads are
bounded, after which the read tool is withheld and only the answer is left. Off in code until measured: it can refuse
a read the plan needed, where a summary took the earlier read out.
"""

from __future__ import annotations

import logging
from typing import Iterable

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "READS_PER_FILE_IN_READ_ONLY_STAGES"
#: `READS_PER_FILE_IN_READ_ONLY_STAGES` set to on or off overrides this.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("A stage that only reads (the technical lead, the scrum master, a reviewer) with thinking off for the "
               "rest of it has its reads decided file by file, as a writing stage's are: what the conversation already "
               "holds is refused with where its text is, and a visit's reads are bounded. Measured: the lead's "
               "replies without reasoning re-read a file in 59% of their reads, against 15% with reasoning.")
#: What the harness records once a visit when the rule starts deciding a stage's reads; the switch-firing check reads it.
SAID = "A stage that only reads has its reads decided file by file with thinking off"
#: The transcript record of it.
RECORD_KIND = "read_only_stage_reads_per_file"

#: The tools that read a file.
_READS = frozenset({"read_file", "read_repository_file"})

#: What the stage is told on each call the rule decides its reads.
NOTICE = (
    "Thinking is off for the rest of this stage, and without it a reply tends to read again what it has already read. "
    "So from here reading is decided file by file: a read of lines this conversation already holds - in the project "
    "memory at its start, or read since its last summary - is refused, and the refusal says where its text is. A file "
    "it does not hold can still be read, and this stage's reads are bounded. When what you have read answers what you "
    "were asked, return your structured response."
)


class _Switch:
    """`READS_PER_FILE_IN_READ_ONLY_STAGES` as the switch registry reads one: off in code until measured."""

    ON_BY_DEFAULT = ON_BY_DEFAULT
    explanation = explanation

    @staticmethod
    def enabled() -> bool:
        return enabled()


switch = _Switch()


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


def applies(tool_names: Iterable[str]) -> bool:
    """With the switch on, whether a stage offered `tool_names` only reads: it can read a file, and nothing it is
    offered changes a file or runs a command. Never raises."""
    try:
        from app.agents.worked_out import ACTING_TOOLS

        names = {str(name) for name in tool_names or ()}
        return enabled() and bool(names & _READS) and not names & ACTING_TOOLS
    except Exception:  # noqa: BLE001 - then reading is decided as before
        return False


def note(stage: str) -> None:
    """Record that this stage's reads are decided file by file from here. Never raises."""
    try:
        from app.observability.transcript import _run_id_from_config, record

        run = _run_id_from_config()
        if run:
            record(run, stage, RECORD_KIND, switch=NAME, message=f"{SAID}: {stage}")
    except Exception:  # noqa: BLE001 - a record never fails a call
        logger.debug("Could not record a read-only stage's reads decided file by file", exc_info=True)


__all__ = ["NAME", "NOTICE", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "applies", "enabled", "explanation", "note",
           "switch"]


declare_switch("READS_PER_FILE_IN_READ_ONLY_STAGES", "Efficiency", reader="switch", signal=SAID, record=RECORD_KIND,
               review_by="2027-01-15")
