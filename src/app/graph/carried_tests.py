"""A test that failed when a part of a brief built in parts ended goes to the dispute before the next part's product is
changed for it (LF.2596).

Measured on two chains: the test that was open when a part ended was wrong, not the product (one wanted a token on the
sign-up route, which the brief leaves open). Carried on as "does not hold yet", it told the next part to bend a right
product to it. So each is kept in the next part's workspace as a test locked contested is: the first defect about it goes
to the dispute before any fixer (`locked_test_judged_first.before_the_fixer`). A test already ruled wrong is not asked
about again; the part's brief says it is not binding.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from app.observability.degraded import degraded

SAID = ("it failed already when the part before this one ended, and no ruling says whether the test or the product is "
        "wrong")


def contest(workspace: str | Path, left_open: Iterable[Mapping[str, Any]]) -> list[str]:
    """Keep each failing test of `left_open` as contested in the workspace; the titles kept. Never raises."""
    from app.graph import locked_test_judged_first as judged_first

    try:
        titles = list(dict.fromkeys(title for entry in left_open for name in entry.get("tests") or []
                                    if (title := judged_first.title_of(name))))
        if titles:
            # Beside the tests whose correction was put back: kept over every lock, until a ruling.
            kept = judged_first._read(workspace)  # noqa: SLF001 - the rulings' own file
            unread = {**(kept.get(judged_first.PUT_BACK_UNSEEN) or {}), **dict.fromkeys(titles, SAID)}
            judged_first._write(workspace, {**kept, judged_first.PUT_BACK_UNSEEN: unread})  # noqa: SLF001
        return titles
    except Exception as error:  # noqa: BLE001 - the tests are judged as any failing test is
        degraded("carried_tests.contest", error)
        return []


__all__ = ["SAID", "contest"]
