"""A product file's draft is told that a byte order mark opening a text file is not part of its text (LF.2083).

Measured on a release-candidate run: the file that reads a spreadsheet's export was written by the per-file drafter,
which was told nothing of the mark - the rule (`specialists.A_TEXT_FILE_S_ENCODING_MARK`) reached only the backend
builder and its lean fixer, and the seed's how-to only the builders the seed rows are injected into - while the
specification said only "open the file with utf-8 encoding". The product kept the mark in its first column's name.

The rule and the language's how-to (`app.plugins.seed.how_to_read_a_text_file`, where stack guidance lives) are said
to each product file's draft, as the normal-form rule is (`normal_form.for_a_draft`).
"""
from __future__ import annotations

from typing import Any

#: Said to a product file's draft, after the builders' own rule: a specification that names an encoding keeps no mark.
FOR_A_DRAFT = (
    "A byte order mark opening a text file the product reads is not part of its text: drop it when the file is read, "
    "even where the specification names only the file's encoding (UTF-8)."
)


def for_a_draft(path: str, stack: Any = None) -> str:
    """The rule, with the language's how-to, for a product file's draft; "" for a test, a document or a configuration."""
    from app.analysis.file_kinds import classify_file
    from app.plugins.seed import how_to_read_a_text_file

    if classify_file(path) != "application":
        return ""
    words = " ".join(str(getattr(stack, field, "") or "") for field in ("language", "framework", "runtime"))
    how = how_to_read_a_text_file(path, words)
    return FOR_A_DRAFT + (f" {how}" if how else "")


__all__ = ["FOR_A_DRAFT", "for_a_draft"]
