"""The review of the locked suite ends at a round that closed none of the points open before it, and a test a finding
calls wrong is locked contested (LF.2579, LF.2580).

Behind `SUITE_REVIEW_ENDS_WHEN_NOTHING_CLOSES`. Measured over 161 small runs: the rounds after the first draft took about
2,000 minutes, 57 suites locked at the fifth round, 129 of 156 first locks still had points open, and more rounds made
neither a stronger suite nor fewer wrong tests. Reading finds what is missing, not what is wrong: of 148 tests later
ruled wrong, 26 had been named in a finding, and the suite was locked anyway.

- **The end.** What each round sends the writers is kept (`sent`). When every one of those points is still open at the
  next review (`closed_nothing`), nothing is sent again: the suite goes to its lock, and a test said there for the
  first time to be one no product can pass still gets its one repair. Only for a suite written before its development:
  the repair of a locked one is held to the tests it was sent for by rules of its own.
- **The contest.** A finding still open at the lock that calls a test wrong, or stricter than what the customer asked,
  keeps that test as contested (`locked_test_judged_first`), so the dispute judges it at its first failure, before a
  fixer bends the product to it. One that only asks for more of a test contests nothing.

Never raises: on any doubt the review goes on, and nothing more is contested.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from app.switches import declare_switch, switch_fired

logger = logging.getLogger(__name__)

NAME = "SUITE_REVIEW_ENDS_WHEN_NOTHING_CLOSES"
#: The switch set to on or off overrides this; off until measured.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("The review of the acceptance suite before the build ends at a round that closed none of the points open "
               "before it, and the suite is locked; a test that a finding still open calls wrong is locked contested, so it "
               "is judged against the brief at its first failure, before any fixer. Off until measured.")

FILE = ".harness/suite-review-points.json"
#: In the lock's record of why it locked.
SAID = "the last round closed none of the points open before it, so the review ended"

_QUOTED = re.compile(r"`([^`]+)`")


def enabled() -> bool:
    from app.switches import is_on

    return is_on(NAME, ON_BY_DEFAULT)


def _headings() -> set[str]:
    from app.acceptance import expected_values_blind, suite_against_the_brief
    from app.graph.acceptance_nodes import REPAIR_ONLY, STRENGTHEN_ONLY

    return {REPAIR_ONLY, STRENGTHEN_ONLY, suite_against_the_brief.HEADING, expected_values_blind.HEADING}


def _about(point: str) -> set[str]:
    """What a point is about: the criteria it names, else the first thing it quotes."""
    from app.acceptance.junit import tags_in

    return set(tags_in(point)) or set(_QUOTED.findall(point)[:1])


def _the_same(one: str, other: str) -> bool:
    from app.graph.suite_gate import _the_same as in_the_same_words

    if one == other:
        return True
    mine, theirs = _about(one), _about(other)
    return (mine == theirs or bool(mine & theirs)) and in_the_same_words(one, other)


def _before(state: Any, root: str | Path) -> list[str]:
    """The points the round before this one sent to the writers; [] when none are known."""
    if state.get("acceptance_return_to"):
        return []
    try:
        kept = json.loads((Path(root) / FILE).read_text(encoding="utf-8"))
        return [str(p) for p in kept["points"]] if int(kept["round"]) == int(state.get("acceptance_round") or 1) - 1 else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def sent(state: Any, update: Any, root: str | Path) -> None:
    """Keep the points this review sends the suite's writers; nothing when off, or when it sends none."""
    if not enabled() or not isinstance(update, Mapping) or update.get("stage") != "acceptance_author":
        return
    try:
        headings = _headings()
        points = [str(p) for p in update.get("acceptance_feedback") or [] if str(p).strip() and str(p) not in headings]
        path = Path(root) / FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"round": int(state.get("acceptance_round") or 1), "points": points}, indent=1) + "\n",
                        encoding="utf-8")
    except Exception:  # noqa: BLE001 - the next round has nothing to compare with, and goes on
        logger.debug("Could not keep the points a review sent", exc_info=True)


def first_said(state: Any, root: str | Path, points: Sequence[Any]) -> list[Any]:
    """Those of `points` that the round before did not send."""
    before = _before(state, root)
    return [point for point in points if not any(_the_same(str(point), old) for old in before)]


def closed_nothing(state: Any, root: str | Path, now: Iterable[Any]) -> bool:
    """Whether every point the round before sent is still among `now`, each matched by one of its own; False when off,
    at a first round, for the repair of a suite already locked, and where a person decides about a suite with a gating
    finding open (thorough delivery): ending early there would only bring the wait for them forward."""
    from app.graph import suite_gate

    if not enabled() or suite_gate.applies(state):
        return False
    try:
        left = [str(point) for point in now]
        before = _before(state, root)
        for old in before:
            still = next((point for point in left if point == old), None) or next(
                (point for point in left if _the_same(point, old)), None)
            if still is None:
                return False
            left.remove(still)
        if before:
            switch_fired("SUITE_REVIEW_ENDS_WHEN_NOTHING_CLOSES", "the review ended at a round that closed nothing")
            logger.warning("The round closed none of the %d point(s) open before it: the suite's review ends", len(before))
        return bool(before)
    except Exception:  # noqa: BLE001 - the review goes on, as before
        logger.debug("Could not tell what a round closed", exc_info=True)
        return False


# --- a test a finding calls wrong -------------------------------------------------------------------------------------

_RIGHT = r"(?:correct|right|conforming|compliant|valid|legitimate)"
_STANDARD = r"(?:brief|criterion|criteria|specification|spec|contract)"
#: A finding's words for a test that is wrong, or asks for more than the customer did.
_CALLS_IT_WRONG = re.compile(
    rf"\b{_RIGHT} (?:product|implementation|service|library|page)\b[^.;]{{0,200}}?\b(?:fails?|failed|cannot pass|refused|rejected)\b"
    rf"|\bfails? (?:a|every|any) (?:{_RIGHT} (?:product|implementation)|product that (?:meets|met|satisfies))\b"
    rf"|\b(?:meets|met|meeting|satisfies) (?:the {_STANDARD}|AC-\d+)\b[^.;]{{0,120}}?\bfails?\b"
    r"|\b(?:test|assertion|expectation|expected \w+|suite)\b[^.;]{0,60}?\b(?:is|are) "
    r"(?:\w+ )?(?:wrong|incorrect|impossible|mistaken|too strict|stricter)\b"
    rf"|\bcontradicts? (?:the |its own |itself\b)(?:\w+ )?{_STANDARD}?\b"
    rf"|\b(?:stricter than|more than) (?:the |its )?(?:own )?{_STANDARD}\b"
    r"|\bforces? (?:a|the|every) (?:\w+ )?product away\b|\bcannot both (?:hold|pass|be true)\b"
    r"|\bcannot pass whatever is built\b", re.I)
#: The same words said to be untrue of the test: "no pair of tests contradicts", "is not wrong".
_DENIED = re.compile(
    r"\b(?:no|not|never|nothing|neither|without|nor)\b[^.;]{0,60}?\b(?:contradict\w*|wrong|incorrect|impossible|strict\w*)\b"
    r"|\b(?:not a (?:defect|fault)|harmless|acceptable|no finding)\b", re.I)
_CLAUSE = re.compile(r"(?<=[.;])\s+")
#: A file and a line of it, however a finding writes them: `page.spec.js:95`, "flow.spec.js line 43", "lines 12-20".
_A_PLACE = re.compile(r"([\w./-]*\w\.[A-Za-z]{1,5})`?(?::| ?\(?lines? )(\d+)")


def calls_a_test_wrong(finding: Any, severity: str = "") -> bool:
    """Whether `finding` says a test is wrong or too strict, not that it checks too little."""
    from app.graph import suite_gate

    text = str(finding)
    if suite_gate.fails_a_correct_product([text], {text: severity or "major"}):
        return True
    return any(_CALLS_IT_WRONG.search(clause) and not _DENIED.search(clause) for clause in _CLAUSE.split(text))


def _the_tests_of(root: str | Path, finding: str, tests: Sequence[str]) -> list[str]:
    """The tests `finding` is about: those it names, else those at the lines it gives, else the one test of its
    criterion; [] when it does not say which."""
    from app.acceptance import suite
    from app.acceptance.junit import tags_in
    from app.graph.locked_test_judged_first import names_the_test, title_of

    if named := [name for name in tests if names_the_test(finding, name)]:
        return named
    titles = {title_of(title) for file, line in _A_PLACE.findall(finding)
              for title in suite._the_tests_at(root, f"`{file}` line {line}")}  # noqa: SLF001 - its own reading
    if at_its_lines := [name for name in tests if title_of(name) in titles]:
        return at_its_lines
    wanted = set(tags_in(finding))
    of_it = [name for name in tests if wanted & set(tags_in(name))]
    return of_it if len(of_it) == 1 else []


def contested(root: str | Path, open_points: Iterable[Any], tests: Iterable[Any],
              graded: Mapping[str, str] | None = None) -> dict[str, str]:
    """{title: the finding} of each locked test that a point the suite is locked with open calls wrong; {} when off."""
    if not enabled():
        return {}
    found: dict[str, str] = {}
    try:
        from app.graph.locked_test_judged_first import MOST_EVIDENCE_CHARS, title_of

        names = [str(name) for name in tests]
        for point in map(str, open_points or ()):
            if calls_a_test_wrong(point, str((graded or {}).get(point) or "")):
                for name in _the_tests_of(root, point, names):
                    found.setdefault(title_of(name), f"the suite's review called it wrong: {point}"[:MOST_EVIDENCE_CHARS])
        if found:
            switch_fired("SUITE_REVIEW_ENDS_WHEN_NOTHING_CLOSES", "a test a finding calls wrong locked contested")
    except Exception:  # noqa: BLE001 - contested by the other rules alone
        logger.debug("Could not read which tests a finding calls wrong", exc_info=True)
    return found


__all__ = ["FILE", "NAME", "ON_BY_DEFAULT", "SAID", "calls_a_test_wrong", "closed_nothing", "contested", "enabled",
           "explanation", "first_said", "sent"]


declare_switch(NAME, "Suite disputes", signal=SAID, review_by="2027-01-20")
