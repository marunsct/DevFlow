"""A value compared with itself is a fault in the product, found by reading the line.

Measured on a finished command line program: a guard meant to compare two things compared one with itself, so it was
always true and raised on the first entry it met. Every check passed. A deliberate change of that comparison went
unnoticed by every test, and the test then written for it held the product to the fault.

Only equality, on the same plain value both sides - a name, a field or an element, never a call, whose two results may
differ - with nothing else on either side. Not inequality: `x != x` is how several languages ask for "not a number".
"""
from __future__ import annotations

import re
from pathlib import Path

#: How each finding begins.
SAYS = "compares a value with itself"
#: Findings reported of one product, at most.
MOST = 5

_VALUE = r"[$@]{0,2}[A-Za-z_][\w$]*(?:(?:\.|\?\.|->|::)[A-Za-z_][\w$]*|\[[\w$]+\])*"
_SAME = re.compile(rf"(?<![\w$@.\])>:])(?P<value>{_VALUE})\s*(?P<operator>===?|\bis\b(?!\s+not\b))\s*(?P=value)(?![\w$])")
#: What may stand before and after the comparison for it to be a whole one: `a + x == x` and `x == x.next` are not.
_BEFORE = re.compile(r"(?:^|[({\[,;?:]|&&|\|\||=>|(?<![=!<>+\-*/%&|^~.])=|\b(?:if|elif|unless|while|until|when|and|or|return|assert|case|guard))\s*$")
_AFTER = re.compile(r"\s*(?:$|[)}\],;:{?]|&&|\|\||//|#|(?:and|or|then|if|else|unless|do)\b)")


def comparison(line: str) -> tuple[int, str] | None:
    """The first comparison of a value with itself in the code line `line`: (the operator's column, its text)."""
    for found in _SAME.finditer(line):
        if _BEFORE.search(line[:found.start()]) and _AFTER.match(line[found.end():]) \
                and not line[found.end():].startswith(("?.", "::")):
            return found.start("operator"), found.group(0)
    return None


def problems(files: list[Path], root: Path) -> list[str]:
    """One finding for each line of the product's own source that compares a value with itself."""
    from app.acceptance.mutation import SOURCE_SUFFIXES, _in_comment_or_string, _lines_that_are_not_code
    from app.analysis.file_kinds import is_application

    said: list[str] = []
    for path in files:
        relative = path.relative_to(root).as_posix()
        if path.suffix.lower() not in SOURCE_SUFFIXES or not is_application(relative):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        not_code = _lines_that_are_not_code(lines, path.suffix)
        for number, line in enumerate(lines, start=1):
            found = comparison(line)
            if found is None or number in not_code or _in_comment_or_string(line, found[0]):
                continue
            said.append(
                f"`{relative}` line {number} {SAYS} (`{found[1]}`): the answer is the same every time, so what it "
                "decides never changes and one of its branches is never reached. Compare it with what was meant, or "
                "take the condition out.")
            if len(said) >= MOST:
                return said
    return said


__all__ = ["MOST", "SAYS", "comparison", "problems"]
