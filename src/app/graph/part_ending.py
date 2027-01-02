"""Whether the next part of a brief built in parts can be built on the part that just ended, by measurement (LF.2591).

Measured over six chains: none reached its last part, and six of their seven stops were the harness refusing to go on
from a working part, four of them with every locked test passing. A part went on only when its release had no blocking
gap, which answers "would this be handed to a customer?". What the next part needs is another question: does the product
start, does the interface it hands on hold, and does what the earlier parts built still work.

So a part that was released and is not the last goes on when its last measured suite says so (`stops`):

- the locked suite ran, and the product started for it;
- every locked test of a criterion the interface names passes, but for a test the dispute ruled wrong;
- every test the product came with from the earlier parts passes, but for one that was open when this part began.

What is open all the same (`open_criteria`) and what the release found (`findings`) go into the next part's brief
(`graph.part_briefs`) and, while nothing closes them (`still_open`), into the last part's verdict (`graph.whole_product`).

No model is asked and nothing is run: the release has just measured the product.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

#: The most findings of one release handed to the next part, and the characters of each.
MOST_FINDINGS = 6
FINDING_CHARS = 300

NO_MEASURE = "no run of the locked suite measured it"
DID_NOT_START = "the product did not start when the locked suite ran"


def _one_line(text: Any, most: int = FINDING_CHARS) -> str:
    said = " ".join(str(text or "").split())
    return said if len(said) <= most else said[: most - 1].rstrip() + "…"


def key_of(text: Any) -> str:
    """A criterion's text as it is compared from one part to the next, where its number differs."""
    return " ".join("".join(c if c.isalnum() else " " for c in str(text or "").lower()).split())


def _tests(result: Mapping[str, Any], cid: str) -> list[Mapping[str, Any]]:
    entry = (result.get("criteria") or {}).get(cid) or {}
    return [test for test in entry.get("tests") or [] if isinstance(test, Mapping)]


def _failing(result: Mapping[str, Any], cid: str) -> list[str]:
    return [str(t.get("name") or "") for t in _tests(result, cid) if t.get("outcome") != "passed"]


def _earlier_failing(result: Mapping[str, Any]) -> list[str]:
    return [str(name) for name in (result.get("earlier") or {}).get("failed") or []]


def _short(names: Sequence[str], most: int = 4) -> str:
    return "; ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def unmeasured(result: Mapping[str, Any]) -> str:
    """Why the product cannot be said to start: its locked suite did not run on it, or it did not start; "" otherwise."""
    from app.acceptance.suite import PRODUCT_DID_NOT_START

    problem = str(result.get("problem") or "")
    if problem.startswith(PRODUCT_DID_NOT_START):
        return DID_NOT_START
    return "" if result.get("ran") and int(result.get("passed") or 0) > 0 else NO_MEASURE


def interface_not_green(result: Mapping[str, Any], bound: Iterable[str], not_counted: Iterable[str],
                        ruled_wrong: Callable[[str], bool]) -> dict[str, str]:
    """{criterion id: why} for each criterion the handed-on interface names (`bound`) that its locked tests do not prove.
    `not_counted` are those QA judged no automated test can check. Pure."""
    skipped = set(not_counted)
    found: dict[str, str] = {}
    for cid in bound:
        if cid in skipped:
            continue
        failing = _failing(result, cid)
        against = [name for name in failing if not ruled_wrong(name)]
        if against:
            found[cid] = f"{cid}, which the handed-on interface names, fails: {_short(against)}"
        elif not failing and not _tests(result, cid):
            found[cid] = f"{cid}, which the handed-on interface names, has no locked test that ran"
    return found


def earlier_tests_broken(result: Mapping[str, Any], known_open: Iterable[str],
                         ruled_wrong: Callable[[str], bool]) -> list[str]:
    """The tests of the earlier parts that fail now and were not open when this part began. Pure."""
    known = set(known_open)
    return [name for name in _earlier_failing(result) if name not in known and not ruled_wrong(name)]


def open_criteria(result: Mapping[str, Any], criteria: Iterable[Any], deferred: Mapping[str, str],
                  measured: Callable[[str], bool], ruled_wrong: Callable[[str], bool], part: int) -> list[dict[str, Any]]:
    """What the part leaves unproven: each criterion that fails or was deferred because it failed, and each one QA
    judged no automated test can check (`untestable`), with its tests that fail and those ruled wrong. Pure."""
    found: list[dict[str, Any]] = []
    for criterion in criteria:
        why = str(deferred.get(criterion.id) or "")
        status = str(((result.get("criteria") or {}).get(criterion.id) or {}).get("status") or "")
        if not why and status not in ("failed", "untested"):
            continue
        failing = _failing(result, criterion.id)
        wrong = [name for name in failing if ruled_wrong(name)]
        found.append({"id": criterion.id, "text": str(criterion.text), "part": part,
                      "tests": [name for name in failing if name not in wrong], "ruled_wrong": wrong,
                      "why": _one_line(why, 160), "untestable": bool(why) and not measured(why)})
    return found


def _closed(entry: Mapping[str, Any], result: Mapping[str, Any]) -> bool:
    """Whether a later part's measurement proves what an earlier one left open: a criterion of the same text passes, or
    every test that was open is among the earlier tests that pass now."""
    if not result.get("ran"):
        return False
    for criterion in (result.get("criteria") or {}).values():
        if isinstance(criterion, Mapping) and key_of(criterion.get("text")) == key_of(entry.get("text")):
            return criterion.get("status") == "passed"
    passing = set((result.get("earlier") or {}).get("passed") or [])
    tests = list(entry.get("tests") or [])
    return bool(tests) and not entry.get("ruled_wrong") and all(name in passing for name in tests)


def still_open(before: Iterable[Mapping[str, Any]], result: Mapping[str, Any],
               own: Iterable[Mapping[str, Any]] = ()) -> list[dict[str, Any]]:
    """What is open after a part: what it leaves open itself (`own`), and what was open `before` it that its last run
    does not prove, each text once. Pure."""
    found = {key_of(entry.get("text")): dict(entry) for entry in before if not _closed(entry, result)}
    for entry in own:
        at = key_of(entry.get("text"))
        first = found.get(at) or {}
        found[at] = {**entry, "part": first.get("part", entry.get("part")),
                     "tests": list(dict.fromkeys([*(first.get("tests") or []), *(entry.get("tests") or [])])),
                     "ruled_wrong": list(dict.fromkeys([*(first.get("ruled_wrong") or []),
                                                        *(entry.get("ruled_wrong") or [])]))}
    return list(found.values())


def findings(gaps: Iterable[Any]) -> list[str]:
    """The release's findings the next part is told: those that would hold a product back, then its known defects, each
    one line; never a note or a cut (`open_criteria` carries those). Pure."""
    from app import completion_verdict

    texts = [str(gap) for gap in gaps or []]
    blocking = [text for text in texts if completion_verdict.is_blocking(text)]
    defects = [text for text in texts if completion_verdict.is_a_known_defect(text)]
    return [_one_line(text) for text in dict.fromkeys([*blocking, *defects])][:MOST_FINDINGS]


__all__ = ["DID_NOT_START", "FINDING_CHARS", "MOST_FINDINGS", "NO_MEASURE", "earlier_tests_broken", "findings",
           "interface_not_green", "key_of", "open_criteria", "still_open", "unmeasured"]
