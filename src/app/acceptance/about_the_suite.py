"""A criterion about the test suite itself is proven by the harness's own run of the suite, not by a test in it (LF.2484).

"The test suite runs headlessly and reports pass/fail by itself" asks nothing of the product. Measured on a command-line
run: its test ran the project's two test commands from inside the locked suite, so it failed whenever any other test
did and the acceptance run started itself; a product that passed every hidden test took 15 rounds and 27 defects and
shipped with that criterion deferred and not deliverable. Six more runs of about 150 tested such a criterion the same
way, and two deferred it as unprovable. The harness runs the suite with no display and nobody watching, and reads its
exit status and its count of passes and failures: that run is the proof. A test that fails is charged to its own
criterion, never to this one.
"""
from __future__ import annotations

import logging
import re
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: What the criterion is shown as tested by.
PROVEN_BY = "the harness's own run of this suite: its exit status, and how many tests passed and failed"
#: Said beside the criterion wherever the criteria are listed for the suite's writers and reviewers.
NOTE = ("proven by the harness's own run of the suite, which has no display and nobody watching: write no test for it, "
        "and never start the suite or the project's test command from inside a test")

_ITS_SUBJECT = re.compile(
    r"^(?:the|all|every|each|its)?\s*(?:(?:automated|acceptance|unit|whole|entire|full|product's|project's|test)\s+)*"
    r"(?:test suite|suite|tests?|checks?)\b(?P<says>.*)$", re.I | re.S)
_RUNS_OR_REPORTS = re.compile(r"\b(?:runs?|pass(?:es)?|reports?|reporting)\b", re.I)
_UNWATCHED = re.compile(
    r"\bheadless(?:ly)?\b|\bby (?:itself|themselves)\b|\bon (?:its|their) own\b|\bunattended\b"
    r"|\b(?:without|no)\b[^.]{0,20}\b(?:human|person|display|one watching)\b", re.I)
#: A demand the run does not show: what must be installed, how long it takes, how much it covers, what it must verify.
_ASKS_MORE = re.compile(
    r"\bstandard library\b|\bthird[- ]party\b|\binstall|\bdependenc|\bseconds?\b|\bminutes?\b|\bcoverage\b|\d+\s*%"
    r"|\bverif(?:y|ies)\b|\bproves?\b|\bviewport\b|\bphone\b|`", re.I)


def is_about_the_suite(text: str) -> bool:
    """Whether a criterion says only that the product's tests run and report by themselves."""
    subject = _ITS_SUBJECT.match(" ".join(str(text or "").split()))
    says = subject.group("says") if subject else ""
    return bool(_RUNS_OR_REPORTS.search(says) and _UNWATCHED.search(says) and not _ASKS_MORE.search(says))


def _commands(root: str | Path) -> list[list[str]]:
    """The project's own test commands: the suite's declared one and those its stack records."""
    from app.acceptance import suite
    from app.stacks import contract

    found: list[list[str]] = []
    declared = suite._command(root)  # noqa: SLF001 - the suite's own command
    if declared:
        found.append([str(word) for word in declared[0]])
    record: Any = (contract.the_pack(root) or (None, {}))[1] or {}
    found += [[str(word) for word in record.get(key) or []] for key in ("acceptance_test", "unit_test")]
    return [command for command in found if len(command) > 1]


_A_LITERAL = re.compile(r"""(['"`])((?:\\.|(?!\1)[^\\\n])*)\1""")


def _runs_one_of(body: str, commands: Sequence[Sequence[str]]) -> bool:
    """Whether a test's code holds a whole command of `commands`: its words each a string of their own, or in one."""
    literals = {found.group(2).strip() for found in _A_LITERAL.finditer(body)}
    for command in commands:
        # The words that say what it runs: the program's own name, and each argument that is no option or its report.
        words = [Path(command[0]).name, *(word for word in command[1:] if not word.startswith("-"))]
        if set(words) <= literals or shlex.join(command) in literals or " ".join(words) in literals:
            return True
    return False


def tests_that_run_their_own_suite(root: str | Path) -> list[str]:
    """The names of the tests written for a criterion about the suite that start one of the project's test commands.
    Never raises."""
    try:
        from app.acceptance import junit, suite

        about = {item.id for item in suite.criteria(root) if is_about_the_suite(item.text)}
        if not about:
            return []
        commands = _commands(root)
        return [name for name, body in suite.test_bodies(root).items()
                if about & set(junit.tags_in(name)) and _runs_one_of(body, commands)]
    except Exception:  # noqa: BLE001 - nothing read, nothing said
        logger.debug("Could not read which tests start the suite", exc_info=True)
        return []


def findings(root: str | Path) -> list[tuple[str, str]]:
    """(test name, what is wrong) for each of `tests_that_run_their_own_suite`."""
    return [(name, (
        f"`{name}` starts the project's own test command from inside the suite: it fails whenever any other test fails, "
        "and the suite starts itself. Its criterion is about the suite, and the harness proves it from its own run of "
        "the suite. Take this test out and write none in its place. This is about the test, not the product."))
        for name in tests_that_run_their_own_suite(root)]


def proof(text: str, passed: int, failed: int, exit_code: Any) -> dict[str, str] | None:
    """The run that proves a criterion about the suite, in the shape of a test's result; None for another criterion and
    for a run that reported no test."""
    if not is_about_the_suite(text) or passed + failed < 1:
        return None
    return {"name": PROVEN_BY, "outcome": "passed",
            "message": f"exit status {exit_code}; {passed} passed, {failed} failed"}
