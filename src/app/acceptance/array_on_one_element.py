"""A browser test that asserts a list of texts on a locator that finds one element: the test's fault, read from its
failure.

In the browser test runner the array form of a text assertion on a locator (`toContainText([...])`,
`toHaveText([...])`) compares one expected entry with each element the locator matches, in order. On a locator that
finds one element it can never pass, however right the product is: the runner prints an expected array longer than the
received one, and the one element's text holds every expected string.

Measured on one run: three locked tests asserted two texts in array form on the one item found by its own title; the
item showed both texts, the fixers worked a right product for over three hours and the sprint was planned again, and
nothing named the tests.

`read(failure)` returns the signature or None; it is strict, and anything it cannot read is None:
- the failure names a locator, and no matcher but `toContainText`/`toHaveText`;
- its diff is of two arrays of plain strings, the received one shorter and not empty;
- one received entry contains every expected string, whitespace ignored.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

#: The evidence line, as defects, the QA lead and the suite's repair read it.
EVIDENCE = "array form on a single element; the one element's text contains every expected string"

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_LOCATOR = re.compile(
    r"Locator:\s*(?P<locator>.+?)(?=\s+(?:Timeout:|-\s*Expected\b|Expected\b|\+\s*Received\b|Received\b|Call log:)|\s*$)",
    re.M)
_MATCHER = re.compile(r"\.(?P<matcher>to[A-Z]\w*)\(")
_TEXT_MATCHERS = frozenset({"toContainText", "toHaveText"})
_ARRAY = re.compile(r"\bArray\s*\[")
#: One entry of the diff's array: an optional side mark, then a quoted string, then an optional comma.
_ENTRY = re.compile(r'\s*(?P<side>[-+])?\s*"(?P<text>(?:\\.|[^"\\])*)"\s*,?')
_CLOSE = re.compile(r"\s*\]")
_HAS_TEXT = re.compile(r"""hasText:\s*(?:'(?P<single>(?:\\.|[^'\\])*)'|"(?P<double>(?:\\.|[^"\\])*)"|/(?P<regex>(?:\\.|[^/\\])+)/)""")
_ONE_PICKED = re.compile(r"\.(?:first|last)\(\)|\.nth\(\s*-?\d+\s*\)")


@dataclass(frozen=True)
class ArrayOnOneElement:
    locator: str
    expected: tuple[str, ...]
    received: tuple[str, ...]
    #: The locator itself says it means one element: `.first()`, `.last()`, `.nth(n)`, or filtered by the text of one
    #: of the expected entries. Then no product meeting the criterion can pass the test.
    narrowed_to_one: bool

    def evidence(self) -> str:
        expected = ", ".join(f'"{text}"' for text in self.expected)
        received = ", ".join(f'"{text[:120]}"' for text in self.received)
        return (f"{EVIDENCE} (locator `{self.locator[:160]}`; expected [{expected}]; received [{received}]). The array "
                "form of a text assertion compares one entry with each element the locator matches, in order; to "
                "check several texts inside one element, assert each text on that element on its own.")


def _unescape(text: str) -> str:
    return re.sub(r"\\(.)", r"\1", text)


def _squeezed(text: str) -> str:
    return "".join(text.split())


def _the_diff(text: str) -> tuple[list[str], list[str]] | None:
    """(expected, received) from the first `Array [ ... ]` diff of plain strings in `text`; None for anything else."""
    start = _ARRAY.search(text)
    if start is None:
        return None
    expected: list[str] = []
    received: list[str] = []
    at = start.end()
    while True:
        if _CLOSE.match(text, at):
            return expected, received
        entry = _ENTRY.match(text, at)
        if entry is None:
            return None
        value = _unescape(entry.group("text"))
        if entry.group("side") != "+":
            expected.append(value)
        if entry.group("side") != "-":
            received.append(value)
        at = entry.end()


def _narrowed_to_one(locator: str, expected: list[str]) -> bool:
    if _ONE_PICKED.search(locator):
        return True
    wanted = {_squeezed(text) for text in expected}
    for found in _HAS_TEXT.finditer(locator):
        said = found.group("single") or found.group("double") or found.group("regex") or ""
        if _squeezed(_unescape(said)) in wanted:
            return True
    return False


def read(failure: str) -> ArrayOnOneElement | None:
    """The signature in one test's failure output, else None. Never raises."""
    try:
        text = _ANSI.sub("", str(failure or ""))
        located = _LOCATOR.search(text)
        if located is None:
            return None
        matchers = {found.group("matcher") for found in _MATCHER.finditer(text[:located.start()])}
        if matchers - _TEXT_MATCHERS:
            return None
        diff = _the_diff(text[located.end():])
        if diff is None:
            return None
        expected, received = diff
        if not received or len(received) >= len(expected) or not all(_squeezed(want) for want in expected):
            return None
        if not any(all(_squeezed(want) in _squeezed(got) for want in expected) for got in received):
            return None
        locator = located.group("locator").strip()
        return ArrayOnOneElement(locator=locator, expected=tuple(expected), received=tuple(received),
                                 narrowed_to_one=_narrowed_to_one(locator, expected))
    except Exception:  # noqa: BLE001 - an unreadable failure is the product's to answer, as before
        return None
