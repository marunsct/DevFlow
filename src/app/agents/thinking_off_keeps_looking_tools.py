"""With thinking off for the rest of a stage, the stage keeps the tools that look (LF.1863).

Behind `THINKING_OFF_KEEPS_LOOKING_TOOLS`: off in code, deployed on since LF.2041 and measured from there.

Once thinking is off for the rest of a stage that writes, each call is offered only what changes a file, runs a
command or gives the answer (`worked_out.acting_tools_only`, LF.1421), and a read sent anyway is decided file by file
(LF.1527). That took `ls`, `grep`, `glob` and `read_command_output` too - the tools a stage needs to fix a failing
command - while the loop it was built against (a reply repeating the call before it) is already handled by the
same-call rule, which withholds a call sent three times running with thinking off. Measured over 54 runs
(reading-limits review 2026-11-30): stages with thinking kept off this way were 66 of 928 and took 168 whole-tool
refusals (39.9 model minutes), a refusal rate of 7.0% of their calls against 2.1% elsewhere. In the live medium run a
testing stage was refused `ls` and `cat` beside its read tool while a check failed on a file it could not see.

With the switch on:
- such a stage keeps `ls`, `grep`, `glob` and `read_command_output`, and its read tools stay listed with every read
  decided file by file (refused only when the conversation or the memory holds the lines);
- `LONG_REASONING_BEFORE_A_READ` acts for one reply only, as its first form did: two long deliberations over a read no
  longer keep thinking off for the rest of the stage (`deliberated_reads.stays_off_in`), the rule that put most of
  those stages there. Its own records (`thinking_off_after_a_read`) still count each reply it acts on.

Off in code, deployed on (LF.2041) with the stop rule of `BUILT_SWITCHES_GO_ON`: with the looking tools kept, a stage without thinking may look more and write later, and
the one-reply form may bring back long deliberations the stage-long form cut.
"""

from __future__ import annotations

import logging
from typing import Any

from app.switches import BUILT_SWITCHES_GO_ON, declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "THINKING_OFF_KEEPS_LOOKING_TOOLS"
#: `THINKING_OFF_KEEPS_LOOKING_TOOLS` set to on or off overrides this.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("With thinking off for the rest of a stage, the stage keeps listings, searches and a command's kept "
               "output, and its reads stay decided file by file, instead of only the tools that change a file or run a "
               "command; a long deliberation over a read turns thinking off for one reply only. Measured: such stages "
               "had 7.0% of their calls refused, against 2.1% elsewhere.")
#: What the harness records once a visit when a stage keeps its looking tools; the switch-firing check reads it.
SAID = "A stage with thinking off keeps the tools that look"
#: The transcript record of it.
RECORD_KIND = "thinking_off_keeps_looking_tools"

#: The tools that look and are kept, beside those that act (`worked_out.ACTING_TOOLS`).
LOOKING_TOOLS = frozenset({"ls", "grep", "glob", "read_command_output"})
#: The tools that read a file, kept listed when the stage's reads are decided file by file.
_READS = frozenset({"read_file", "read_repository_file"})

#: What each such call is told, in place of `worked_out.ACTING_ONLY_NOTICE`.
NOTICE = (
    "Thinking is off for the rest of this stage, and without it a reply tends to repeat the call before it: the same "
    "call sent three times running is withheld. Reading is decided file by file: a read of lines this conversation "
    "already holds - in the project memory at its start, or read since its last summary - is refused, and the refusal "
    "says where its text is; a file it does not hold can still be read, and listings, searches and a command's kept "
    "output still work. Make the change your work so far settled on, run the check that shows whether it held, or "
    "return your structured response."
)


class _Switch:
    """`THINKING_OFF_KEEPS_LOOKING_TOOLS` as the switch registry reads one: off in code, deployed on (LF.2041)."""

    ON_BY_DEFAULT = ON_BY_DEFAULT
    explanation = explanation

    @staticmethod
    def enabled() -> bool:
        return enabled()


switch = _Switch()


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


def _named(tool: Any) -> str:
    if isinstance(tool, dict):
        return str(tool.get("name") or (tool.get("function") or {}).get("name") or "")
    return str(getattr(tool, "name", "") or "")


def kept(tools: list[Any], reads_per_file: bool) -> list[Any]:
    """`tools` kept to those that act or look, and the read tools when reads are decided file by file."""
    from app.agents.worked_out import ACTING_TOOLS

    allowed = ACTING_TOOLS | LOOKING_TOOLS | (_READS if reads_per_file else frozenset())
    return [tool for tool in tools if _named(tool) in allowed]


def note(stage: str) -> None:
    """Record that this stage keeps its looking tools with thinking off. Never raises."""
    try:
        from app.observability.transcript import _run_id_from_config, record

        run = _run_id_from_config()
        if run:
            record(run, stage, RECORD_KIND, switch=NAME, message=f"{SAID}: {stage}")
    except Exception:  # noqa: BLE001 - a record never fails a call
        logger.debug("Could not record a stage keeping its looking tools", exc_info=True)


__all__ = ["LOOKING_TOOLS", "NAME", "NOTICE", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "enabled", "explanation", "kept",
           "note", "switch"]


declare_switch("THINKING_OFF_KEEPS_LOOKING_TOOLS", "Efficiency", reader="switch", on=BUILT_SWITCHES_GO_ON, signal=SAID,
               record=RECORD_KIND, review_by="2027-01-15")
