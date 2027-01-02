"""A repaired test that asks one control for another text than a passing test does goes back once (LF.2469).

Measured on a page product: a dispute's repair made one test expect a region's whole text to be a word and the number,
while seven passing lines of the suite expect the number alone of the same region. It was locked on the harness's
checks without anybody reading it, no page could pass the suite from then on, and two criteria shipped deferred.

So, once a repaired suite has been run on the product and before it is locked: for each test the repair changed that
fails, each check of it is held beside the checks of the tests that pass. The same check on the same control - the
line is the same up to the value expected - asked for the value alone in one and for words around it in the other is a
contradiction whatever the product shows. It goes back to the writers once, both lines quoted, the passing tests in the
repair's scope. Two different texts are no finding: one control says different things at different moments. Nothing
here names a runner; the lines that check are read by each language's own patterns. Never raises.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, NamedTuple

logger = logging.getLogger(__name__)

#: In the repair's record, once its contradictions were sent back.
SENT = "contradictions_sent"
MOST_FINDINGS = 3
MOST_PASSING_SHOWN = 4
LEAST_CONTROL_CHARS = 12

_QUOTED = re.compile(r"""'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)"|`((?:\\.|[^`\\])*)`""")
_A_VALUE_IN_IT = re.compile(r"\$?\{[^}]*\}|%[sd]")
_A_WORD = re.compile(r"[^\W\d_]{2,}")
_COMPARED = re.compile(r"^(?P<what>.*?[^=!<>])==+(?!=)(?P<value>[^=].*)$")


class Expectation(NamedTuple):
    """One check: what it is made on, as written, and the value it expects."""

    on: str
    value: str


def expectation(line: str) -> Expectation | None:
    """A check's line as what it reads and the value it expects: the last argument list of a call, or what follows
    `==`. None when what it reads names nothing in quotes, or is denied."""
    text = " ".join(str(line).split()).rstrip(";").strip()
    found = None
    if text.endswith(")"):
        depth = 0
        for at in range(len(text) - 1, -1, -1):
            depth += {")": 1, "(": -1}.get(text[at], 0)
            if depth == 0:
                found = Expectation(text[:at], text[at + 1:-1].strip())
                break
    if (found is None or not _QUOTED.search(found.on)) and (compared := _COMPARED.match(text)):
        found = Expectation(compared.group("what").strip(), compared.group("value").strip())
    if found is None or not found.value or len(found.on) < LEAST_CONTROL_CHARS or not _QUOTED.search(found.on):
        return None
    return None if re.search(r"\.not\b|\bnot\s|!\s*$", found.on) else found


def _words(value: str) -> set[str]:
    """The words an expected value fixes: those in its quoted text, what is filled in aside."""
    quoted = " ".join(next(part for part in match.groups() if part is not None) for match in _QUOTED.finditer(value))
    return {word.casefold() for word in _A_WORD.findall(_A_VALUE_IN_IT.sub(" ", quoted))}


def _says_what(value: str) -> bool:
    """Whether a value can be read at all: quoted text, a number, or a value turned into text."""
    return bool(_QUOTED.search(value) or re.fullmatch(r"-?\d+(?:\.\d+)?", value) or re.match(r"\w*[sS]tr(?:ing)?\(", value))


def contradict(one: Expectation, other: Expectation) -> bool:
    """Whether two checks of one control cannot both hold: the value alone for one, words around it for the other."""
    return (one.on == other.on and _says_what(one.value) and _says_what(other.value)
            and bool(_words(one.value)) != bool(_words(other.value)))


def findings(repo_root: str | Path, result: Any) -> list[str]:
    """One finding for each repaired test that fails on the product and contradicts a passing one; [] when none, when
    no repair is open, or when this repair was sent back for it before. Marks it sent, and puts the passing tests in
    the repair's scope, so that the writers may settle it either way."""
    from app.acceptance import suite, suite_repair
    from app.acceptance.repair_outcome import its_own_name

    try:
        record = suite_repair.read(repo_root)
        under_repair = [str(name) for name in suite._state(repo_root).get("repairing") or []]  # noqa: SLF001
        if not record or record.get(SENT) or not under_repair or not getattr(result, "ran", False):
            return []
        root = Path(repo_root)
        locked = suite._the_files_of(root / suite.SNAPSHOT_DIR)  # noqa: SLF001
        outcomes: dict[str, set[str]] = {}
        for test in result.report.tests:
            outcomes.setdefault(its_own_name(test.name), set()).add(test.outcome)
        repaired: list[tuple[str, str, str]] = []
        passing: list[tuple[str, str, str]] = []
        for path in suite.suite_files(repo_root):
            relative = path.relative_to(root).as_posix()
            text = path.read_text(encoding="utf-8", errors="replace")
            was = suite._tests_by_name(relative, locked.get(relative, ""))  # noqa: SLF001
            for title, block in suite._tests_by_name(relative, text).items():  # noqa: SLF001
                had = outcomes.get(its_own_name(title), set())
                lines = suite._checks_in(relative, block)  # noqa: SLF001
                if had == {"passed"}:
                    passing += [(relative, title, line) for line in lines]
                elif "failed" in had and title in was and any(suite._same_test(title, n) for n in under_repair):  # noqa: SLF001
                    before = suite._checks_in(relative, was[title])  # noqa: SLF001
                    repaired += [(relative, title, line) for line in lines if line not in before]
        found: dict[str, str] = {}
        others: set[str] = set()
        for relative, title, line in repaired:
            mine = expectation(line)
            if mine is None or title in found or len(found) >= MOST_FINDINGS:
                continue
            against = [(name, text) for _, name, text in passing
                       if (theirs := expectation(text)) is not None and contradict(mine, theirs)]
            if not against:
                continue
            others |= {name for name, _ in against}
            found[title] = (
                f"`{relative}`: the repaired test `{title}` fails on the product and contradicts tests that pass. It "
                f"checks `{line[:240]}`, and the same control is held to another text by "
                + "; ".join(f"`{name}` (`{text[:240]}`)" for name, text in dict(against[:MOST_PASSING_SHOWN]).items())
                + ". No product gives one control both texts. Decide from the brief, and from the specification where "
                "the brief leaves it open, which text is right, and make every test of that control expect it: the "
                "tests named here may all be changed for this. This is about the tests, not the product.")
        if found:
            suite.repairing(repo_root, sorted(others), on=suite_repair.ON_A_JUDGEMENT)
            suite_repair.marked(repo_root, SENT)
            logger.warning("%d repaired test(s) contradict passing tests of the suite: %s", len(found), "; ".join(found))
        return list(found.values())
    except Exception:  # noqa: BLE001 - the suite is locked on the other checks, as before
        logger.debug("Could not hold the repaired tests beside the suite's others", exc_info=True)
        return []


__all__ = ["Expectation", "SENT", "contradict", "expectation", "findings"]
