"""A fixer asked for a unit test that notices a deliberate change adds one: it does not rewrite the tests there (LF.1902).

A mutation finding (`app.acceptance.mutation_guided`) asks for one unit test that fails with a deliberate change and
passes without it. Measured on one run: each such request was answered by writing the project's spec file whole; the
earlier unit tests in it were rewritten, then failed as regressions, the sprint was planned again three times, and a
55-minute sprint took 159.

While the fix stage of such a finding runs, a whole-file write of an existing unit-test file that keeps less than
`KEPT_SHARE` of the file's lines (compared as lines, whitespace aside, in any order), or a delete of one, is refused
with the reason, through the file tools' usual refusal: nothing is written and the writer is told to add its test
beside the others. A short file (under `LEAST_LINES` lines) is the writer's to rewrite. Language-agnostic: lines,
not any runner's way of naming its tests.

The mode is registered by `app.graph.defect_fix_modes` when the stage begins and read here by the file tools, keyed by
the run and the stage, as `app.tools.tests_only_writes` is.
"""
from __future__ import annotations

import threading
from collections import Counter
from pathlib import Path
from typing import Any

#: The share of an existing unit-test file's lines a write must keep: more than a fifth rewritten is a rewrite.
KEPT_SHARE = 0.8
#: A unit-test file with fewer lines than this (blank lines aside) may be rewritten whole.
LEAST_LINES = 8
#: Words every refusal here carries, for a caller that tells the next attempt what was refused.
MARK = "keeps the unit tests already in it"

_lock = threading.Lock()
_holding: set[tuple[str, str]] = set()


def hold(run_id: str | None, stage: str) -> None:
    with _lock:
        _holding.add((str(run_id or ""), stage))


def release(run_id: str | None, stage: str) -> None:
    with _lock:
        _holding.discard((str(run_id or ""), stage))


def holds(run_id: str | None, stage: str) -> bool:
    with _lock:
        return (str(run_id or ""), stage) in _holding


def _lines(text: str) -> Counter:
    return Counter(line.strip() for line in str(text or "").splitlines() if line.strip())


def kept_share(before: str, after: str | None) -> float:
    """The share of `before`'s lines (blank lines aside) that `after` still has; 0 when `after` is None (deleted)."""
    old = _lines(before)
    total = sum(old.values())
    if not total:
        return 1.0
    if after is None:
        return 0.0
    return sum((old & _lines(after)).values()) / total


def judged(root: str | Path, relative: str, before: str, after: str | None) -> str | None:
    """The refusal of writing `after` over a unit-test file that held `before` (None: deleting it), or None. Pure."""
    from app.analysis.file_kinds import classify_file

    if classify_file(relative) != "test" or sum(_lines(before).values()) < LEAST_LINES:
        return None
    share = kept_share(before, after)
    if share >= KEPT_SHARE:
        return None
    done = "delete" if after is None else f"rewrite {round((1 - share) * 100)}% of"
    return (
        f"Refused: this would {done} '{relative}', and a fix asked for a unit test that notices a deliberate change "
        f"{MARK}: it adds its test beside them. The tests there pass and are the product's record; rewriting them is "
        "how earlier tests fail as regressions. Add the new test with an edit, or write the file with every line "
        "already in it kept as it is and the new test added. Nothing was written."
    )


def refusal(root: Path, target: Path, content: str | None) -> str | None:
    """The refusal for the running stage writing `content` over an existing unit-test file (None: deleting it), or None."""
    if not _holding:
        return None
    try:
        from app.observability.transcript import _run_id_from_config, _stage_from_config

        if not holds(_run_id_from_config(), str(_stage_from_config("") or "")) or not target.is_file():
            return None
        relative = target.resolve().relative_to(Path(root).resolve()).as_posix()
        before = target.read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - a guard that cannot decide lets the call through
        return None
    return judged(root, relative, before, content)


__all__: list[Any] = ["KEPT_SHARE", "LEAST_LINES", "MARK", "hold", "holds", "judged", "kept_share", "refusal", "release"]
