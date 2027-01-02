"""Whether a repair of the locked suite lost anything, read test by test and not by how many ran (LF.2468).

Counted alone, two right repairs read as a loss. A wrong row taken out of the table of a test sent for repair leaves
fewer cases. And a passing test a dispute ruled wrong - the product had been bent to it - fails once it is right, which
is what the ruling asked for; the count put the wrong test back.

What a repair may not do is unchanged, and is now asked of each test by name: every test it was not sent for still
runs, and still passes if it passed; a test it was sent for still runs, and no fewer of its cases pass - unless it was
itself ruled wrong while it passed, and then it must still run every case. Where either measurement names no tests, the
counts decide, as before. Pure.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Sequence

#: The case a runner adds to a parametrized test's name; never a criterion's tag (`[AC-3]`).
_ITS_CASE = re.compile(r"\s*\[(?![A-Za-z]{2}-\d+\])[^\[\]]*(?:\[[^\]]*\][^\[\]]*)*\]$")


def its_own_name(name: Any) -> str:
    """A test's own name, in every form it is known by: past its file and its enclosing blocks, its case aside."""
    last = re.split(r" › |::", str(name or "").strip())[-1].strip()
    return _ITS_CASE.sub("", last).strip() or last


def outcomes(tests: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """{test name: its outcome} of the tests that ran; a skipped test did not."""
    return {str(test.get("name")): str(test.get("outcome")) for test in tests
            if test.get("name") and test.get("outcome") in ("passed", "failed")}


def of_the_saved(saved: Mapping[str, Any]) -> dict[str, str]:
    """The outcomes in a saved measurement (`suite.last_result`), or {} when it does not name every test it counts."""
    found: dict[str, str] = {}
    for group in ("criteria", "change_requests"):
        for entry in (saved.get(group) or {}).values():
            found.update(outcomes((entry or {}).get("tests") or []))
    return found if len(found) == int(saved.get("passed") or 0) + int(saved.get("failed") or 0) else {}


def loses_nothing(before: Mapping[str, str], now: Mapping[str, str], sent: Sequence[str],
                  ruled_wrong: Sequence[str] = ()) -> bool:
    """Whether the suite that ran as `now` lost nothing the one that ran as `before` had, for a repair sent for `sent`.

    `ruled_wrong`: those of `sent` a judgement sent, by the name it gave. One of them named without a case may fail
    where it passed."""
    if not before or not now:
        return False
    mine = {its_own_name(name) for name in sent}
    whole = {its_own_name(name) for name in ruled_wrong if its_own_name(name) == re.split(r" › |::", str(name))[-1].strip()}
    cases_before: dict[str, list[str]] = {}
    for name, outcome in before.items():
        own = its_own_name(name)
        if own in mine:
            cases_before.setdefault(own, []).append(outcome)
        elif name not in now or (outcome == "passed" and now[name] != "passed"):
            return False
    for own, had in cases_before.items():
        has = [outcome for name, outcome in now.items() if its_own_name(name) == own]
        if not has:
            return False
        if has.count("passed") < had.count("passed") and not (own in whole and len(has) >= len(had)):
            return False
    return True


__all__ = ["its_own_name", "loses_nothing", "of_the_saved", "outcomes"]
