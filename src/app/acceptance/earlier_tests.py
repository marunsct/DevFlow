"""The acceptance tests a product came with, apart from this run's own (M2.26).

A later part of a brief built in parts starts on the product before it, whose acceptance suite is in the same folder
and whose tests carry that part's criterion numbers. Measured: the second part had three criteria, and 35, 7 and 6 tests
were counted under them, most of them the first part's tests of its own AC-1, AC-2 and AC-3. One of those failing failed a
criterion it says nothing about.

So a criterion is judged by this run's tests when it has any: a test the product came with, in a file this run has not
changed, is not one. It still runs, and is still held as the seeded product's baseline (`regression_contract`).
"""
from __future__ import annotations

import json
import logging
import subprocess
from collections.abc import Iterable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _as_seeded(root: Path, commit: str, relative: str) -> str | None:
    from app.tools.version_control import git_safely

    try:
        shown = subprocess.run([*git_safely(), "-C", str(root), "show", f"{commit}:{relative}"], capture_output=True,
                               text=True, errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return shown.stdout if shown.returncode == 0 else None


def names(repo_root: str | Path) -> frozenset[str]:
    """The tests declared only in suite files that are as the product came with them; empty for a run that was not
    seeded from a run. Never raises."""
    try:
        from app.acceptance import suite
        from app.acceptance.regression_contract import SEEDED_FILE

        root = Path(repo_root)
        if not (root / SEEDED_FILE).is_file():
            return frozenset()
        provenance = json.loads((root / SEEDED_FILE).read_text(encoding="utf-8")).get("provenance") or {}
        commit = str(provenance.get("commit") or "")
        if provenance.get("type") != "run" or not commit:
            return frozenset()
        earlier: set[str] = set()
        own: set[str] = set()
        for path in suite.suite_files(root):
            text = path.read_text(encoding="utf-8", errors="replace")
            as_it_came = _as_seeded(root, commit, path.relative_to(root).as_posix()) == text
            (earlier if as_it_came else own).update(suite._declared_in(text))  # noqa: SLF001 - the suite's own reading
        return frozenset(earlier - own)
    except Exception:  # noqa: BLE001 - every test counts, as before
        logger.debug("Could not tell the tests the product came with", exc_info=True)
        return frozenset()


def is_one(name: str, earlier: frozenset[str]) -> bool:
    """Whether a reported test is one of `earlier`: by its title, its describe titles before it or its parameters after."""
    return any(name == title or name.endswith(f" {title}") or name.startswith(f"{title}[") for title in earlier)


def outcomes(repo_root: str | Path, tests: Iterable[Any]) -> dict[str, list[str]]:
    """{"passed": names, "failed": names} of the reported `tests` the product came with; {} for a run not seeded from a
    run. Kept with the suite's result: a criterion judged by its own run's tests says nothing of these."""
    earlier = names(repo_root)
    if not earlier:
        return {}
    here = [test for test in tests if is_one(test.name, earlier)]
    return {kind: [test.name for test in here if test.outcome == kind] for kind in ("passed", "failed")}


__all__ = ["is_one", "names", "outcomes"]
