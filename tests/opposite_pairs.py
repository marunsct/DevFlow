"""The pairs of a whole specification that `design_revision_cross_checked.opposite_statements` takes as opposite.

It matches words, and now only chooses which lines a revision is asked to bring into line
(`design_revision_cross_checked.brought_into_line`); the tests of what it takes as a pair read a whole document.
"""
from __future__ import annotations

from typing import Any

from app.graph import design_revision_cross_checked as cross


def opposite_pairs(specification: Any) -> list[str]:
    """Each pair once, as `"subject": `section` says ... - `other` says ...`."""
    sections = {name: cross.claims(value) for name, value in cross._dumped(specification).items()
                if name != "open_questions"}
    found: dict[frozenset, str] = {}
    for name, said in sections.items():
        others = {other: theirs for other, theirs in sections.items() if other != name}
        for subject, section, statement, other, their in cross.opposite_statements({name: said}, others):
            found.setdefault(frozenset({(section, statement), (other, their)}),
                             f'"{subject}": `{section}` says: {statement} - `{other}` says: {their}')
    return list(found.values())
