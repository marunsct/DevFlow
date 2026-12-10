"""Awkward data in the acceptance suite (`AWKWARD_DATA_IN_THE_SUITE`, review 2026-12-09, small item 9).

The acceptance tests are written from the specification, which copies the brief's examples, so a criterion that
computes or parses is tested with the brief's own tidy values. Measured on a CSV summary brief: the product's four bugs
- a decimal that was not round, a separator inside a quoted text value, a value at a limit, a malformed record - all
sat outside those examples, and the suite passed it. With the switch on, the suite's writer is asked, and the
mechanical review checks, that each criterion that computes or parses has at least one test whose input is not the
brief's own example.

Nothing here runs a test: the writer is told the rule (`author_rule`), and the review reads the suite's text
(`tests_fed_only_the_brief_s_data`).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Sequence

from app.switches import declare_switch

logger = logging.getLogger(__name__)

ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("Each criterion that computes or parses has at least one acceptance test whose input is not the brief's "
               "own example: asked of the suite's writer and checked by the suite's review. Measure: quality and edge "
               "scores, reclassifications per run.")


def enabled() -> bool:
    from app.switches import is_on

    return is_on("AWKWARD_DATA_IN_THE_SUITE", ON_BY_DEFAULT)


#: A criterion that computes or parses: a count, a total, an average, a length, a parsed record, a separator.
_COMPUTES_OR_PARSES = re.compile(
    r"\b(?:counts?|counted|counting|number of|how many|totals?|sums?|averages?|mean|median|minimum|maximum|"
    r"smallest|largest|calculat\w*|comput\w*|pars(?:e|es|ed|ing)|csv|decimals?|statistics?|percent\w*|ratio|"
    r"separat\w*|delimit\w*|convert\w*|length|limits?|truncat\w*|frequen\w*)\b", re.I)

#: Said to the suite's writer; its first words are the switch's firing signal.
SAID = "Where a criterion computes or parses something"
AUTHOR_RULE = (
    f"- {SAID} - a count, a total, an average, a length, a parsed record - at least one of its tests feeds an input "
    "that is not the brief's own example: a decimal that is not round (19.99, 0.1), the other separator inside a text "
    "value (a comma inside a quoted field of a file that separates fields with semicolons), a value at a limit "
    "(exactly the limit, one past it, an empty input), or a malformed record. Work out its expected result from what "
    "the brief says, not from what its example happens to show: a product that handles only the example passes every "
    "test that uses only the example.\n"
)


def computes_or_parses(text: str) -> bool:
    """Whether a criterion computes or parses something."""
    return bool(_COMPUTES_OR_PARSES.search(str(text or "")))


def author_rule(criteria_texts: Sequence[str]) -> str:
    """The rule for the suite's writer when some criterion computes or parses; "" otherwise, or with the switch off."""
    if not enabled() or not any(computes_or_parses(text) for text in criteria_texts or ()):
        return ""
    return AUTHOR_RULE


#: A decimal in a test's code, not part of a longer name or version: `19.99`, `-0.1`.
_A_DECIMAL = re.compile(r"(?<![\w.])-?\d+\.(\d+)(?![\w.])")
#: A quoted text value holding a separator, inside a record of a test's text: `"Widget, large",3` or `\n\"a;b\";`. A
#: quoted string of the test's own code is not one: it is preceded by a bracket or a space, not a separator.
_A_QUOTED_FIELD = re.compile(
    r"""(?:^|[,;|'`]|\\[nt])(\\?"[^"\n\\]*[,;|][^"\n\\]*\\?")(?=[,;|]|\\[nrt]|['`]|$)""", re.M)
#: A quoted text value of a test's code holding two kinds of separator.
_A_STRING = re.compile(r"""'([^'\n]*)'|"([^"\n]*)"|`([^`\n]*)`""")
#: An input at a limit: an empty text passed in, a negative number, a long text made by repeating one.
_AT_A_LIMIT = (
    re.compile(r"""[(,]\s*(""|'')\s*[,)]"""),
    re.compile(r"""(?:(?<![\w.\-])|(?<=\\[nt]))(-\d+(?:\.\d+)?)(?![\w.])"""),
    re.compile(r"""(['"`][^'"`\n]*['"`]\s*\*\s*\d{2,}|\.repeat\(\s*\d{2,}\s*\))"""),
)
#: A text passed with a number beside it: `("hello", 5)`, `truncate('abc', 2)`.
_A_TEXT_AND_A_NUMBER = re.compile(r"""(['"])((?:\\.|(?!\1)[^\\\n])*)\1\s*,\s*(\d+)\b""")
#: Whitespace other than a space or a line break inside a text value: a tab, a carriage return.
_OTHER_WHITESPACE = (r"\t", r"\r", "\t")
#: What comes just before an expected value, not an input: `toBe(""`, `assertEqual(x, ""`, `!== -1`.
_EXPECTED_BEFORE = re.compile(r"(?:==|toBe\w*\(|Equal\w*\(|expect\(|toHave\w*\()[^()\n]{0,30}$")
#: A test named or written for a malformed or invalid input.
_MALFORMED = re.compile(
    r"\b(?:malformed|invalid|corrupt\w*|garbage|broken|bad|unparse?able|not a number|non numeric|nan)\b", re.I)


def _awkward(code: str, title: str, brief: str) -> bool:
    """Whether a test's code feeds some input that is not the brief's own example."""
    for match in _A_DECIMAL.finditer(code):
        fraction = match.group(1)
        if fraction.strip("0") and fraction not in ("5", "50") and match.group(0).lstrip("-") not in brief:
            return True
    for match in _A_QUOTED_FIELD.finditer(code):
        field = match.group(1).replace("\\", "")
        if re.search(r"\w", field) and field not in brief:
            return True
    for match in _A_STRING.finditer(code):
        value = next(group for group in match.groups() if group is not None)
        if value in brief:
            continue
        # Two kinds of separator in one value, one of them written as data is, with nothing after it: "a,b;c".
        marks = [mark for mark in (",", ";", "\\t", "\t", "|") if mark in value]
        if len(marks) >= 2 and re.search(r"[,;|]\S", value):
            return True
        # Whitespace the brief's examples never show: a tab or a carriage return inside the text.
        if any(mark in value and mark not in brief for mark in _OTHER_WHITESPACE):
            return True
    # A text with a number within one of its length beside it: an input at its limit, or one past it.
    for match in _A_TEXT_AND_A_NUMBER.finditer(code):
        text, number = re.sub(r"\\.", "x", match.group(2)), int(match.group(3))
        if abs(len(text) - number) <= 1 and match.group(0) not in brief:
            return True
    for limit in _AT_A_LIMIT:
        for match in limit.finditer(code):
            before = code[max(0, match.start() - 40):match.start() + 1]
            if match.group(1) not in brief and not _EXPECTED_BEFORE.search(before):
                return True
    return bool(_MALFORMED.search(title.replace("_", " ")))


def tests_fed_only_the_brief_s_data(repo_root: str | Path, brief_text: str) -> list[str]:
    """Each criterion that computes or parses none of whose tests feeds an input other than the brief's own example.

    A criterion with no test is another check's. A test's file's shared data - its constants, its parametrize lists -
    counts as the test's own. [] with the switch off, or when the suite cannot be read.
    """
    if not enabled():
        return []
    try:
        from app.acceptance import suite
        from app.acceptance.junit import tags_in

        computing = [c for c in suite.criteria(repo_root) if computes_or_parses(" ".join((c.text, *c.covers)))]
        if not computing:
            return []
        bodies = suite.test_bodies(repo_root)
        files = []
        for path in suite.suite_files(repo_root):
            try:
                files.append(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
        brief = brief_text or ""
        findings = []
        for criterion in computing:
            carrying = {name: body for name, body in bodies.items() if criterion.id in tags_in(name)}
            if not carrying:
                continue
            shared = []
            for text in files:
                if any(body in text for body in carrying.values()):
                    for body in bodies.values():
                        text = text.replace(body, "\n")
                    shared.append(text)
            if any(_awkward(body, name, brief) for name, body in carrying.items()) or any(
                    _awkward(text, "", brief) for text in shared):
                continue
            named = ", ".join(f"`{name}`" for name in sorted(carrying)[:4])
            findings.append(
                f"{criterion.id} computes or parses, and its tests ({named}) feed only the brief's own examples or "
                "values as tidy as them: a product that handles only those passes them. Add a test whose input is not the brief's example - a "
                "decimal that is not round, the other separator inside a text value, a value at a limit, or a "
                "malformed record - with its expected result worked out from what the brief says."
            )
        return findings
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        logger.debug("Could not read the suite's data", exc_info=True)
        return []


__all__ = ["AUTHOR_RULE", "ON_BY_DEFAULT", "SAID", "author_rule", "computes_or_parses", "enabled",
           "tests_fed_only_the_brief_s_data"]


declare_switch("AWKWARD_DATA_IN_THE_SUITE", "Acceptance criteria", signal=SAID, review_by="2027-01-15")
