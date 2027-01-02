"""What a part's brief says beside the brief's own words: what the part before it left open, what its release found, and,
for a part built a second time, why the first was not taken further (LF.2592, LF.2593).

Composed from the plan each time a part is started, never added to the text kept, so an ending written twice says it once.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.graph.part_ending import FINDING_CHARS

#: The most open criteria one brief names; the rest stay in the plan and in the last part's verdict.
MOST_OPEN = 8
_MOST_TESTS = 6

#: Over the open criteria, where the part's brief lists its criteria: each is a criterion of this part too, so this
#: run writes its own test of it. In a brief that is prose the heading must not turn them into the only criteria.
OPEN_AS_CRITERIA = "## Acceptance criteria still open from the previous part"
OPEN_IN_PROSE = "## Left open by the previous part"
OPEN_SAID = ("Each of these was not proven when the previous part ended, and is part of this part. Either the product or "
             "the test is wrong: read the brief's words first. A failing test named here is judged against the brief "
             "before the product is changed for it, and a test ruled wrong is not binding.")
FOUND = "## Found when the previous part was released"
FOUND_SAID = ("The harness found these in the product this part starts from. Put right each one that is a fault of that "
              "product; none of them asks for new behaviour.")
AGAIN = "## This part is built a second time"


def again_said(why: str, *, first: bool) -> str:
    """Why the part is built again, and what this run starts from."""
    start = "from nothing" if first else "from the previous part's product again"
    said = " ".join(str(why or "no reason was recorded").split())[:FINDING_CHARS].rstrip(" .")
    return f"The first attempt at it was not taken further: {said}. Nothing of it is here: this run starts {start}."


def _names(names: Sequence[str]) -> str:
    shown = "; ".join(f"`{name}`" for name in names[:_MOST_TESTS])
    return shown + (f" and {len(names) - _MOST_TESTS} more" if len(names) > _MOST_TESTS else "")


def _open(base: str, entries: Sequence[Mapping[str, Any]]) -> list[str]:
    from app.acceptance.criteria import from_brief

    lines = [OPEN_AS_CRITERIA if len(from_brief(base)) >= 2 else OPEN_IN_PROSE, "", OPEN_SAID, ""]
    for entry in entries[:MOST_OPEN]:
        lines.append(f"- {' '.join(str(entry.get('text') or entry.get('id') or '').split())}")
        # On lines of their own: a list line is read as the criterion, word for word.
        if entry.get("tests"):
            lines.append(f"  Failing: {_names(list(entry['tests']))}")
        if entry.get("ruled_wrong"):
            lines.append(f"  Ruled wrong against the brief, not binding: {_names(list(entry['ruled_wrong']))}")
    return lines


def composed(base: str, *, left_open: Iterable[Mapping[str, Any]] = (), found: Iterable[str] = (),
             again: str = "") -> str:
    """The part's brief (`base`) with what it is told of the parts before it; `base` itself when there is nothing. Pure."""
    entries = [entry for entry in left_open if not entry.get("untestable")]
    sections: list[list[str]] = []
    if again:
        sections.append([AGAIN, "", again])
    if entries:
        sections.append(_open(base, entries))
    listed = [str(line) for line in found if str(line).strip()]
    if listed:
        sections.append([FOUND, "", FOUND_SAID, "", *(f"- {line}" for line in listed)])
    if not sections:
        return base
    return base.rstrip() + "".join("\n\n" + "\n".join(lines) for lines in sections) + "\n"


__all__ = ["AGAIN", "FOUND", "FOUND_SAID", "MOST_OPEN", "OPEN_AS_CRITERIA", "OPEN_IN_PROSE", "OPEN_SAID", "again_said",
           "composed"]
