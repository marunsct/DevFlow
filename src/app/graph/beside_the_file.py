"""What a reply holds outside the block its file is read from: the document itself, or words that take part of it back.

Measured over 18,463 stored drafting replies. 23 were a document sent without a block around it: one of its own examples
was taken for the file, 188 characters of 8,439 in one. 8 gave the whole file and then corrected a part of it ("Replace
them with:"), and the file was saved with the fault its writer had just named.
"""
from __future__ import annotations

import re

from app.graph.last_copy import MARKDOWN, is_a_copy

_HEADING = re.compile(r"\s*#{1,6}[ \t]+\S")
_OPENS_MARKDOWN = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[ \t]*(?:" + "|".join(sorted(MARKDOWN)) + r")\b", re.M | re.I)
_FENCE_LINE = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[^\n]*$", re.M)
#: A block under this share of a reply, or of the file before it, is a part: an example, or a correction.
PART = 0.5
#: Said between a file and a part of it: the file is wrong there.
_SAYS_IT_IS_WRONG = re.compile(r"(?i)\b(?:correct(?:ed|ion)|wrong|replace (?:it|this|that|them|these|those))\b")
#: Said after a file with no block following: only where the words open as a correction of it.
_OPENS_AS_A_CORRECTION = re.compile(r"(?i)(?:(?:one|a|two) )?corrections?\b(?: to\b|:)")
#: The most of the writer's own words told back to it.
MOST_WORDS = 600


def is_the_document(text: str, blocks: list[str], path: str = "") -> bool:
    """Whether the whole reply is a Markdown document with nothing around it, and `blocks` are its examples.

    It opens with a heading, no block is labelled Markdown (that one would be the document), and no block is most of
    it (that one would be the file, under a heading of the reply's own). A `path` that is no document is never one.
    """
    if not blocks or not _HEADING.match(text) or _OPENS_MARKDOWN.search(text):
        return False
    if path:
        from app.analysis.file_kinds import classify_file

        if classify_file(path) != "document":
            return False
    return max(map(len, blocks)) < len(text.strip()) * PART


def taken_back(text: str, blocks: list[str], file: str) -> str:
    """The reply's words that say a part of the `file` it just gave is wrong, or "" when it says no such thing clearly.

    Clear is words of a correction with the corrected part in a block of its own after them, or words that open as one.
    A whole copy written again is not this: that copy is the file (`last_copy`).
    """
    if file not in blocks:
        return ""
    after = blocks[len(blocks) - blocks[::-1].index(file):]
    beside = text[text.rfind(file) + len(file):]
    if after:
        parts = all(block.strip() and len(block) < len(file) * PART and not is_a_copy(file, block) for block in after)
        words = beside[:beside.find(after[0])]
        says = _SAYS_IT_IS_WRONG.search(words)
    else:
        parts, words = True, beside
        says = None
    words = _FENCE_LINE.sub("", words).strip()
    return words if parts and (says or _OPENS_AS_A_CORRECTION.match(words)) else ""


def sent_back(path: str, words: str) -> str:
    """What the writer of a file it took back in part is told."""
    return (f"`{path}` was not saved: after the block you said that a part of it is wrong:\n{words[:MOST_WORDS]}\n\n"
            "Only the block is saved, so a correction given beside it is lost. Reply with the complete content of "
            f"`{path}` again, in one fenced code block, with every correction made in it and nothing after it.")


__all__ = ["is_the_document", "sent_back", "taken_back"]
