"""How much of a product a stuck sprint leaves undelivered, by its tests as well as its criteria (M2.26).

Measured on a part of a brief built in parts: 47 tests under 3 criteria, 43 passing; the four that failed touched two
criteria, and the run was stopped as "2 of 3 criteria undelivered - more than half the product" on a product that
passed 15 of the brief's 17 hidden tests. Counted whole, a criterion that holds thirty tests weighs the same as one that
holds one. So a failing criterion counts by the share of its tests that fail; one deferred, or with no test that ran,
counts whole, as before.

And a part of a brief whose suite passes but for a few tests is nearly done: with `CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART`
on, what it leaves open goes into the next part's brief, and the chain goes on (`app.graph.chained_parts`).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.switches import declare_switch, is_on

#: `CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART` is off in code like every switch: it builds on a part with a known fault.
ON_BY_DEFAULT = False
#: The most of a part's locked tests that may fail for it to be nearly done.
MOST_OPEN = 0.10
#: What a criterion carried into the next part is said to be, in its part's stated cuts.
CARRIED_SAID = "open when this part ended, and carried into the next part's brief"


def enabled() -> bool:
    return is_on("CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART", ON_BY_DEFAULT)


def share_of(entry: Mapping[str, Any]) -> float:
    """How much of one failing criterion is undelivered, from 0 to 1: the share of its tests that did not pass."""
    tests = [t for t in entry.get("tests") or [] if isinstance(t, Mapping)]
    if not tests:
        return 1.0
    return sum(1 for t in tests if t.get("outcome") != "passed") / len(tests) or 1.0


def more_than_half(deferred: int, failing: Iterable[Mapping[str, Any]], criteria: int) -> bool:
    """Whether the deferred criteria and the undelivered share of the failing ones are more than half of `criteria`."""
    return (deferred + sum(share_of(entry) for entry in failing)) * 2 > criteria


def nearly_done(result: Mapping[str, Any] | None) -> bool:
    """Whether the suite's last result says all but a few of its tests pass: it ran, and at most `MOST_OPEN` failed."""
    passed, failed = int((result or {}).get("passed") or 0), int((result or {}).get("failed") or 0)
    return bool((result or {}).get("ran")) and passed > 0 and failed <= (passed + failed) * MOST_OPEN


def left_open(result: Mapping[str, Any] | None, ids: Iterable[str]) -> list[dict[str, Any]]:
    """Each criterion of `ids` with its text and its tests that did not pass, from the suite's last result."""
    entries = (result or {}).get("criteria") or {}
    return [{"id": cid, "text": str((entries.get(cid) or {}).get("text") or ""),
             "tests": [str(t.get("name") or "") for t in (entries.get(cid) or {}).get("tests") or []
                       if t.get("outcome") != "passed"]}
            for cid in ids]


__all__ = ["CARRIED_SAID", "MOST_OPEN", "ON_BY_DEFAULT", "enabled", "left_open", "more_than_half", "nearly_done", "share_of"]


declare_switch("CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART", "Run scope", signal=CARRIED_SAID, review_by="2027-01-31")
