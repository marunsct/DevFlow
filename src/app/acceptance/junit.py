"""Read a JUnit XML report into one result per test.

JUnit XML is the one report format every runner the stack packs use can write:
Playwright (`junit` reporter), `node --test` (`--test-reporter=junit`), pytest
(`--junitxml`), Vitest, Jest (through `jest-junit`), Go and Cargo through
converters. Reading it - rather than each runner's console output - is what
lets the harness judge a run without knowing which runner produced it.

Everything here degrades rather than raises: a missing or malformed report is
an empty result, and the caller decides what an absent report means.
"""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

#: A criterion or change-request id inside a test's name. A runner whose test
#: names are free text writes `[AC-3]`; one whose names are identifiers writes
#: `test_ac3_...` or `test_AC_3_...`. Several may appear in one name, since a
#: test may prove more than one criterion. Not preceded by a letter or digit, so
#: `pac3` and `access` are not tags.
#:
#: Any dash a model types: on one run every id in a milestone review was
#: written `AC\u20112` (a non-breaking hyphen), so the harness saw no criterion
#: in it, could not tell that all four belonged to later sprints, and the
#: sprint was sent back three times and escalated over work not yet due.
TAG = re.compile(
    r"(?<![A-Za-z0-9])(AC|CR)[-_\u2010-\u2015\u2212\ufe58\ufe63\uff0d]?(\d+)(?![0-9])", re.I
)


def tags_in(text: str) -> tuple[str, ...]:
    """The criterion and change-request ids `text` names, as `AC-3`, in order."""
    found = (f"{kind.upper()}-{int(number)}" for kind, number in TAG.findall(text))
    return tuple(dict.fromkeys(found))


#: The dashes `TAG` reads between a kind and its number, as escapes each regex flavour reads.
_DASHES = {
    "js": r"[-_‐-―−﹘﹣－]",
    "re2": r"[-_\x{2010}-\x{2015}\x{2212}\x{fe58}\x{fe63}\x{ff0d}]",
}


def pattern_for(ids: Sequence[str], flavour: str = "js") -> str:
    """A regular expression a runner can filter test names with: a name carrying any of `ids`, as `TAG` reads it.

    "js" is a JavaScript (and Python) expression to apply ignoring case; "re2" (Go, Rust) has no look-around, so it
    takes the character either side of the id instead, and carries its own case flag. "" when `ids` holds no id.
    """
    numbers: dict[str, list[str]] = {}
    for item in ids:
        found = TAG.fullmatch(str(item).strip())
        if found:
            numbers.setdefault(found.group(1).upper(), []).append(str(int(found.group(2))))
    if not numbers:
        return ""
    dash = _DASHES["re2" if flavour == "re2" else "js"]
    either = "|".join(
        f"{kind}{dash}?0*(?:{'|'.join(dict.fromkeys(listed))})" for kind, listed in sorted(numbers.items())
    )
    if flavour == "re2":
        return f"(?i)(?:^|[^A-Za-z0-9])(?:{either})(?:[^0-9]|$)"
    return f"(?<![A-Za-z0-9])(?:{either})(?![0-9])"


#: How much of a failure message is kept per test. A stack trace past this is
#: rarely what a fix stage needs, and many failures make a long report.
MAX_MESSAGE_CHARS = 1_500


@dataclass(frozen=True)
class TestResult:
    """One test case as the runner reported it."""

    name: str
    suite: str = ""
    file: str = ""
    #: The `<testsuite>` names around it, outermost first, joined by " › ":
    #: where Node's reporter writes a test's `describe` block, its `classname`
    #: being "test" for every test.
    within: str = ""
    outcome: str = "passed"  # passed | failed | skipped
    message: str = ""
    seconds: float = 0.0

    @property
    def tags(self) -> tuple[str, ...]:
        """The criterion and change-request ids this test names, in order; its suite's only when its name has none.

        Playwright's `classname` is the spec file, so a file named for one criterion tagged every test in it: a test of
        AC-5 failing in `ac-3.spec.js` charged AC-3, the round raised it, dispatch found it passing and closed it, and
        the next round raised it again - the loop `unstable.py` describes, on a right product (deep review, acceptance
        A1). The test's own name carries its `describe` titles too, so nothing it names is lost.
        """
        return tags_in(self.name) or tags_in(f"{self.within} {self.suite}")


@dataclass
class Report:
    """Every test in one report."""

    tests: list[TestResult] = field(default_factory=list)
    found: bool = False  # whether a parseable report existed at all
    #: How many tests the report says it holds, in the runner's own count (Node's `<!-- tests N -->`, the `tests`
    #: attribute of the whole); None when it says none. More than `tests` is a report read in part (LF.2186).
    counted: int | None = None

    @property
    def passed(self) -> int:
        return sum(1 for test in self.tests if test.outcome == "passed")

    @property
    def failed(self) -> int:
        return sum(1 for test in self.tests if test.outcome == "failed")

    @property
    def skipped(self) -> int:
        return sum(1 for test in self.tests if test.outcome == "skipped")


#: pytest's own shortening of a long message attribute: its first lines, then this, the whole failure in the body.
_SHORTENED = re.compile(r"\s*\[\+\d+ more lines?; full report in element text\]\s*$")
#: Of a body past the limit, the share kept from its end - where a traceback names what was raised.
_FROM_THE_END = 2 / 3


def _text_of(element: ET.Element) -> str:
    """A failure's message attribute and body, joined and trimmed; past the limit its end is what is kept.

    Measured on a run whose product stopped starting: the attribute was pytest's shortened head - the traceback's
    first frames and "[+35 more lines; ...]" - and the body was cut from its start, so eleven fixers in a row saw
    neither the exception the service raised nor its last lines, and each fix was reverted for the same unseen cause.
    """
    message = _SHORTENED.sub("", element.get("message") or "").strip()
    body = (element.text or "").strip()
    # pytest's body repeats the message's lines: kept once, the limit goes to the traceback.
    # (An attribute's line breaks are read as spaces, so the two are compared word by word.)
    if message and body and " ".join(message.split()) in " ".join(body.split()):
        message = ""
    text = "\n".join(part for part in (message, body) if part)
    if len(text) <= MAX_MESSAGE_CHARS:
        return text
    tail = int(MAX_MESSAGE_CHARS * _FROM_THE_END)
    head = MAX_MESSAGE_CHARS - tail - 5
    return text[:head].rstrip() + "\n...\n" + text[-tail:].lstrip()


#: Node's reporter says its total in a comment after the last test: `<!-- tests 20 -->`.
_NODE_S_TOTAL = re.compile(r"<!--\s*tests\s+(\d+)\s*-->")


def _counted(root: ET.Element, text: str) -> int | None:
    """The total the runner wrote into the report: Node's closing comment, the whole's `tests`, or its suites'."""
    if found := _NODE_S_TOTAL.findall(text):
        return int(found[-1])
    try:
        if root.get("tests") is not None:
            return int(root.get("tests") or 0)
        suites = [suite for suite in root if suite.tag.lower() == "testsuite"] if root.tag.lower() == "testsuites" \
            else [root] if root.tag.lower() == "testsuite" else []
        if suites and all(suite.get("tests") is not None for suite in suites):
            return sum(int(suite.get("tests") or 0) for suite in suites)
    except ValueError:
        return None
    return None


#: An XML character reference left in an attribute after parsing: the reporter escaped it twice.
_STILL_ESCAPED = re.compile(r"&(?:quot|amp|lt|gt|apos|#\d+|#x[0-9a-fA-F]+);")


def _as_written(value: str | None) -> str:
    """A title or suite name as its test wrote it.

    Some reporters escape an attribute twice: measured, Node's JUnit reporter wrote a title's `"` as `&amp;quot;`, so
    the parsed name kept `&quot;`, two tests that ran were called "never ran" for five rounds, and the run failed. A
    value that still holds a character reference after parsing is unescaped once more.
    """
    value = (value or "").strip()
    return html.unescape(value) if _STILL_ESCAPED.search(value) else value


def parse(text: str) -> Report:
    """Parse a JUnit XML document. A malformed document is an empty report."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return Report()
    report = Report(found=True, counted=_counted(root, text))
    parent_of = {child: parent for parent in root.iter() for child in parent}

    def suites_around(case: ET.Element) -> str:
        names: list[str] = []
        node = parent_of.get(case)
        while node is not None:
            if node.tag.lower() == "testsuite" and _as_written(node.get("name")):
                names.append(_as_written(node.get("name")))
            node = parent_of.get(node)
        return " \u203a ".join(reversed(names))

    for case in root.iter("testcase"):
        outcome = "passed"
        message = ""
        for child in case:
            tag = child.tag.lower()
            if tag in {"failure", "error"}:
                outcome = "failed"
                message = _text_of(child)
                break
            if tag == "skipped":
                outcome = "skipped"
                message = _text_of(child)
        try:
            seconds = float(case.get("time") or 0)
        except ValueError:
            seconds = 0.0
        report.tests.append(
            TestResult(
                name=_as_written(case.get("name")),
                suite=_as_written(case.get("classname")),
                file=(case.get("file") or "").strip(),
                within=suites_around(case),
                outcome=outcome,
                message=message,
                seconds=seconds,
            )
        )
    return report


def read(path: str | Path) -> Report:
    """Parse the report at `path`; an absent or unreadable file is an empty report.

    A directory is every report in it, read as one: some runners write one file
    per test class (Maven's Surefire, Gradle) and cannot be asked for one.
    """
    path = Path(path)
    if path.is_dir():
        merged = Report()
        counts: list[int | None] = []
        for part in sorted(path.glob("*.xml")):
            found = read(part)
            merged.found = merged.found or found.found
            merged.tests.extend(found.tests)
            counts.append(found.counted)
        merged.counted = sum(counts) if counts and None not in counts else None  # type: ignore[arg-type]
        return merged
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return Report()
    return parse(text)


def clear(path: str | Path) -> None:
    """Remove the report at `path` before a run writes it again: the file, or every report in its directory."""
    path = Path(path)
    if path.is_dir():
        for part in path.glob("*.xml"):
            part.unlink(missing_ok=True)
    else:
        path.unlink(missing_ok=True)
