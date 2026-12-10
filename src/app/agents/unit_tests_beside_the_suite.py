"""Unit tests asked only for what the locked acceptance suite does not reach (Fable review 2026-12-09, item S11;
behind `UNIT_TESTS_BESIDE_THE_SUITE`).

Measured over five delivered products of the small briefs: the product's own unit tests were 5 to 35 times its code -
one service's single unit test file held 93 functions over 1,198 lines that repeated the status matrix its locked
acceptance suite already checked, and a library of 45 lines had 483 lines of unit tests beside 1,066 of acceptance
tests. The writers of unit tests are never shown the locked suite, so they test the whole interface again; each copy
is one more place a fix round rewrites when the code changes.

With the switch on, whoever writes a unit test file - the draft of the file, and a builder whose work order holds
one - is shown the locked suite's tests by name and asked for unit tests only of the behaviour those do not reach.
Nothing is removed mechanically: telling a unit test's assertion from a locked test's in every language is not
something a file reading can do reliably, so the measure is the unit test lines a product ships against its code.

Off in code until measured: fewer unit tests may let a fixer find a fault more slowly.
"""
from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False

#: The words every request it changes carries, which the audit's switch-firing check reads.
SAID = "Unit tests beside the locked suite"

#: The most locked test names shown; past it, how many more.
MOST_NAMES = 80

RULE = (
    f"{SAID}: the locked acceptance suite already checks this product through its interface, by the tests named "
    "below. Write unit tests only for behaviour those tests do not reach: an edge the interface cannot produce, a "
    "parser's, a store's or a format's failure path, a helper's arithmetic, a value at its limit - a few tests each. "
    "Do not check again a status, a response, a message or an output one of those tests already checks through the "
    "interface: that check is the suite's, and a second copy is one more test to rewrite whenever the code changes."
)


def enabled() -> bool:
    return is_on("UNIT_TESTS_BESIDE_THE_SUITE", ON_BY_DEFAULT)


def the_locked_tests(repo_root: str | Path) -> list[tuple[str, str]]:
    """(file, test name) for every test of the locked acceptance suite; [] when none is locked. Never raises."""
    try:
        from app.acceptance import suite

        if not suite.is_locked(repo_root):
            return []
        return list(dict.fromkeys(suite.declared_tests(repo_root)))
    except Exception:  # noqa: BLE001 - no names, nothing said
        logger.debug("Could not read the locked suite's tests", exc_info=True)
        return []


def _named(tests: list[tuple[str, str]]) -> str:
    """The locked tests by file, at most `MOST_NAMES` names, then how many more."""
    by_file: dict[str, list[str]] = {}
    for file, name in tests[:MOST_NAMES]:
        by_file.setdefault(file, []).append(name)
    lines = [f"- `{file}`: " + "; ".join(names) for file, names in by_file.items()]
    if len(tests) > MOST_NAMES:
        lines.append(f"- and {len(tests) - MOST_NAMES} more")
    return "\n".join(lines)


def section(repo_root: str | Path) -> str:
    """The rule with the locked tests named, when the switch is on and a suite is locked; else ""."""
    if not enabled():
        return ""
    tests = the_locked_tests(repo_root)
    if not tests:
        return ""
    return f"--- {SAID} ---\n{RULE}\n{_named(tests)}"


def _a_unit_test(repo_root: str | Path, path: str) -> bool:
    """Whether `path` is a test file of the product's own, not one of the locked suite's."""
    from app.analysis.file_kinds import classify_file

    if classify_file(path) != "test":
        return False
    try:
        from app.acceptance import suite

        where = suite.relative_directory(repo_root)
    except Exception:  # noqa: BLE001 - no suite folder known: the file is the product's
        where = ""
    clean = str(path).strip().lstrip("./")
    return not (where and (clean == where or clean.startswith(where.rstrip("/") + "/")))


def for_a_draft(repo_root: str | Path, path: str) -> str:
    """The section for the draft of a unit test file; "" for any other file. Never raises."""
    try:
        return section(repo_root) if _a_unit_test(repo_root, path) else ""
    except Exception:  # noqa: BLE001 - the request as it was
        return ""


def for_a_work_order(repo_root: str | Path, files: Iterable[Any]) -> str:
    """The section, with a blank line after it, for a work order that writes a unit test file; else "". Never raises."""
    try:
        if not any(_a_unit_test(repo_root, PurePosixPath(str(f)).as_posix()) for f in files or ()):
            return ""
        found = section(repo_root)
        return f"{found}\n\n" if found else ""
    except Exception:  # noqa: BLE001 - the request as it was
        return ""


__all__ = ["MOST_NAMES", "ON_BY_DEFAULT", "RULE", "SAID", "enabled", "for_a_draft", "for_a_work_order", "section",
           "the_locked_tests"]


declare_switch("UNIT_TESTS_BESIDE_THE_SUITE", "Specification and test size", signal=SAID, review_by="2027-01-15")
