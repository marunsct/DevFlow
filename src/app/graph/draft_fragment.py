"""A draft that holds a part of the file it replaces is sent back, naming the lines that would go (M2.23).

Measured on a delivered product: a work order touched a 209-line README, the draft was the five lines of one of its
examples, the write was accepted at the first attempt, and a review that called it blocking did not stop it shipping.
`repository._a_fragment_sent_as_the_file` refuses such a write by the definitions it drops, and a document defines none.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

#: A file this short may become anything: it is what a stub or a small configuration looks like.
LEAST_LINES = 30
#: A draft under this share of the file's lines is a part of it, or a file started again.
FRAGMENT_SHARE = 0.25
#: How many of the lines that would go are named.
MOST_LINES_NAMED = 12

#: The phrase `drafting.CONTENT_REFUSALS` knows this refusal by.
WOULD_LOSE = "of the lines it has now"

#: A work order that asks for less of a file says so in a sentence that names it.
_ASKS_FOR_LESS = re.compile(
    r"\b(?:remov|delet|replac|rewrit|shorten|shrink|split|mov|extract|trim|reduc|condens|simplif|strip|start(?:ed|ing)? over)"
    r"\w*", re.I)


def lines_lost(before: str, draft: str) -> list[str]:
    """The lines of `before` that `draft`, a fragment of it, would leave out; [] when it is no fragment."""
    had = [line.rstrip() for line in before.splitlines() if line.strip()]
    sent = [line.rstrip() for line in draft.splitlines() if line.strip()]
    if len(had) < LEAST_LINES or len(sent) >= len(had) * FRAGMENT_SHARE:
        return []
    kept = set(sent)
    return [line for line in had if line not in kept]


def _asks_for_less(path: str, work_order: str) -> bool:
    name = PurePosixPath(path).name.lower()
    return any(name in sentence.lower() and _ASKS_FOR_LESS.search(sentence)
               for sentence in re.split(r"(?<=[.!?;])\s+|\n", work_order or ""))


def sent_back(path: str, before: str, draft: str, work_order: str) -> str:
    """What the draft's writer is told when it would lose most of the file unasked, or ""."""
    lost = [] if _asks_for_less(path, work_order) else lines_lost(before, draft)
    if not lost:
        return ""
    # Headings and definitions say what a file holds better than its first lines do: the least indented, in order.
    named = [line for line in lost if not line.startswith((" ", "\t"))][:MOST_LINES_NAMED] or lost[:MOST_LINES_NAMED]
    shown = "\n".join(f"  {line[:160]}" for line in named)
    more = f"\n  ... and {len(lost) - len(named)} more" if len(lost) > len(named) else ""
    return (f"The draft of `{path}` was not written: it would replace the whole file and lose {len(lost)} {WOULD_LOSE}, "
            "and the work order does not ask for that. Reply with the complete file: everything it has now that still "
            f"holds, with this work order's change made in it. Lines that would be lost:\n{shown}{more}")


__all__ = ["WOULD_LOSE", "lines_lost", "sent_back"]
