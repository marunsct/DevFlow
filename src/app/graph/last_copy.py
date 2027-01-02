"""The last complete copy of a file a reply holds more than once: what its writer settled on.

A model sometimes finishes a file, sees a fault in it, says so ("Wait - `re` is not imported. Corrected file:") and
writes the whole file again. Measured over 18,463 stored drafting replies: in 52 the withdrawn copy was saved, because
the longest block was taken and the withdrawn one is often the longer. In one more, a Markdown file, both copies and the
words between them were saved as one document, since a Markdown block runs to the reply's last fence.
"""
from __future__ import annotations

import re

#: A later block that begins as the file does is the file again when it holds this share of the file's lines. The
#: lowest measured was 0.52, and every one from there up was the file again; a corrected function or import block alone
#: held 0.07 at most.
LEAST_SHARE_KEPT = 0.5
#: The share asked of a block that begins otherwise: a correction can add an import above the first line.
LEAST_SHARE_KEPT_WITH_ANOTHER_START = 0.8

_FENCE = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[ \t]*([^\n`]*?)[ \t]*$")
#: The languages that name a Markdown document: such a block holds fenced blocks of its own.
MARKDOWN = frozenset({"markdown", "md", "mdx", "gfm"})


def _said(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def is_a_copy(earlier: str, later: str) -> bool:
    """Whether `later` is the whole of `earlier` written again, corrected, and not a part of it or another file."""
    had, has = _said(earlier), _said(later)
    if not had or not has:
        return False
    kept = len(set(had) & set(has)) / len(set(had))
    return kept >= (LEAST_SHARE_KEPT if had[0] == has[0] else LEAST_SHARE_KEPT_WITH_ANOTHER_START)


def copies_in(document: str) -> list[str]:
    """The complete copies a Markdown document holds, in order, without the words between them; [document] when it is
    one document.

    Two copies meet at a fence that closes nothing (every block before it is closed), then, with no other fence between,
    one that opens a Markdown block, and what follows is the document again. A well-formed document has no such place:
    a bare fence after closed blocks opens one, and a fence that names a language cannot stand inside it.
    """
    lines = document.splitlines(keepends=True)
    fences = [(number, found.group(1).lower().split()) for number, line in enumerate(lines)
              if (found := _FENCE.match(line.rstrip("\r\n")))]
    for (stray, closes), (opener, language) in list(zip(fences, fences[1:]))[::2]:
        if closes or not language or language[0] not in MARKDOWN:
            continue
        before, after = "".join(lines[:stray]), "".join(lines[opener + 1:])
        rest = copies_in(after)
        if is_a_copy(before, rest[0]):
            return [before, *rest]
    return [document]


def the_file_among(blocks: list[str]) -> str:
    """The block that is the file: the longest, or the last later one that is the whole of it written again."""
    longest = max(range(len(blocks)), key=lambda number: len(blocks[number]))
    later = [block for block in blocks[longest + 1:] if is_a_copy(blocks[longest], block)]
    return later[-1] if later else blocks[longest]


__all__ = ["MARKDOWN", "copies_in", "is_a_copy", "the_file_among"]
