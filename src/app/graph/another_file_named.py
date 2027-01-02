"""A rewrite of one file may name another file to change instead.

Measured: a fixer was handed the file that reads a schema and told to correct that one file. It had been shown the
schema too, and wrote the fault - a missing separator in it - in a comment of the file it was given; the schema was never
changed and the product was given up.

So the request for one file offers this answer (`OFFER`), and a reply that takes it is read by `named_in`: the named file
is rewritten in the same round, and the file it was asked for is left as it is.
"""
from __future__ import annotations

import re

#: The line a reply names the other file with.
SAYS = "Change instead:"
#: How many other files one fix follows.
MOST_FOLLOWED = 2

_A_LINE = re.compile(rf"^[ \t>*_]*{re.escape(SAYS)}[ \t*_]*[`\"']?([^\s`\"'*]+)[`\"']?[ \t*_.]*$", re.I | re.M)
#: The most lines beside it: a reply that holds a whole file too is that file's rewrite.
_MOST_LINES = 8


def offer(path: str) -> str:
    """What a request for `path` says of another file."""
    return (f"If the cause is in another file shown above, and no change of `{path}` is the right fix, do not work "
            f"around it in `{path}`: reply with the one line `{SAYS} <that file's path>` and nothing else. You are then "
            "asked for that file.")


def named_in(reply: str) -> str:
    """The file a reply names to change instead, or "" for a reply that is a file or an edit."""
    text = str(reply or "").strip()
    lines = [line for line in text.splitlines() if line.strip() and not line.strip().startswith("```")]
    found = _A_LINE.search(text)
    return found.group(1).removeprefix("./").lstrip("/") if found and len(lines) <= _MOST_LINES else ""


__all__ = ["MOST_FOLLOWED", "SAYS", "named_in", "offer"]
