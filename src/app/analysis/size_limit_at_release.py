"""A limit the brief sets on the product's lines of code, measured at release and named where it is missed (M2.28).

The reviews were told the product's size against the limit its own documents state, and nothing at release was: a
product over the brief's limit read plain "delivered". Measured on one run, the count itself was in dispute as well: a
specialist counted every line (551 against a maximum of 500), the harness the lines that are neither blank nor comment
(390), and the delivery named only the first. So a limit missed by the harness's count is a known defect of the
delivery, and one kept by that count alone is a note giving both numbers. The run is not held for either.
"""
from __future__ import annotations

import re
from pathlib import Path

from app.observability.degraded import degraded

#: How the gap of a missed limit opens; `app.completion_verdict` reads it as a known defect.
MISSED = "At release the product is over the brief's limit on its size: "
#: How the note of a limit kept by one way of counting opens.
BY_ONE_COUNT = "The brief's limit on the product's size is kept by one way of counting only: "

_WORDS = r"lines?\s+of\s+(?:source\s+|application\s+)?code\b"
_A_LIMIT = re.compile(
    r"(?:\bmax(?:imum)?(?:\s+of)?|\bno\s+more\s+than|\bat\s+most|\bunder|\bwithin|\bfewer\s+than|\bless\s+than"
    r"|\bup\s+to|\blimit(?:ed)?\s+(?:of|to)|\bcapped\s+at)[\s:]*(?P<before>\d[\d,]*)\s+" + _WORDS
    + r"|(?P<after>\d[\d,]*)\s+" + _WORDS + r"\s*(?:,\s*)?(?:\(?\s*max(?:imum)?\b|or\s+(?:less|fewer)\b|at\s+most\b)",
    re.I)
#: The limit is one file's, function's or part's, not the product's.
_PART = r"(?:file|module|function|class|component|method)"
_OF_A_PART = re.compile(rf"\b(?:per|each|every|any|no)\s+(?:\w+\s+)?{_PART}(?:s|es)?\b"
                        rf"|^\W*(?:the\s+)?{_PART}(?:s|es)\b", re.I)


def the_brief_s_limit(brief: str) -> int | None:
    """The most lines of code the brief allows the whole product, the smallest where it names several; None when it
    names none. Pure."""
    limits = []
    for line in (brief or "").splitlines():
        for sentence in re.split(r"(?<=[.;])\s+", line):
            found = _A_LIMIT.search(sentence)
            if found and not _OF_A_PART.search(sentence):
                limits.append(int((found["before"] or found["after"]).replace(",", "")))
    return min((limit for limit in limits if limit > 0), default=None)


def gap(limit: int, code: int, lines: int) -> str:
    """What the release says of a product of `code` lines that are neither blank nor comment, `lines` in all; "" when
    it is within `limit` by either count. Pure."""
    if code > limit:
        return (f"{MISSED}{code:,} lines of code against a maximum of {limit:,}, {code - limit:,} over, counted without "
                "blank lines, comments, tests or what the harness set up.")
    if lines > limit:
        return (f"{BY_ONE_COUNT}{code:,} lines of code against a maximum of {limit:,} without blank lines and comments, "
                f"{lines:,} with them.")
    return ""


def at_release(root: str | Path, brief: str) -> list[str]:
    """The gap or note for the product in `root` against the limit `brief` sets; [] when it sets none. Never raises."""
    try:
        limit = the_brief_s_limit(brief)
        if limit is None:
            return []
        from app.analysis.integration_checks import _measure_sizes, _orphans_quietly, _source_files

        root = Path(root).resolve()
        files = _source_files(root)
        application, _, _, code = _measure_sizes(files, root, _orphans_quietly(files, root))
        said = gap(limit, sum(code.get(name, 0) for _, name in application), sum(lines for lines, _ in application))
        return [said] if said else []
    except Exception as error:  # noqa: BLE001 - a count that cannot be made is not a reason to lose the release
        degraded("release.size_limit", error)
        return []


__all__ = ["BY_ONE_COUNT", "MISSED", "at_release", "gap", "the_brief_s_limit"]
