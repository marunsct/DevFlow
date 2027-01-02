"""A suite for a product that exists and runs, most of whose tests find nothing listening, is at fault itself (M2.22).

Measured on three changes to delivered services: the suite's own fixtures said the service is "expected to be listening
already" and nothing started it. 38 of 38, 39 of 41 and 25 of 26 tests were refused a connection at the lock; the
suite was locked all the same, and the product's fixers were sent the failures for up to two and a half hours. The
product ran: it was delivered before the run began.

Before the lock the product is still the delivered one, so most of the suite refused a connection says the suite does
not start it. Once locked, a change may have broken how the product starts, and then the same is said only of a suite
no file of which starts anything.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_NOTHING_LISTENING = re.compile(r"\b(?:ECONNREFUSED|Connection refused|connect: connection refused|actively refused it)\b", re.I)
#: How a test file starts a program, across the languages suites are written in.
_STARTS_A_PROGRAM = re.compile(
    r"\bstart\.sh\b|\bsubprocess\b|\bPopen\b|\bchild_process\b|\bspawn\w*\s*\(|\bwebServer\b|\bProcessBuilder\b|"
    r"\bexec\.Command\b|\bProcess\.Start\b|\bCommand::new\b|\bproc_open\b|\bpopen\b|\bProcess\.(?:new|spawn)\b")


def _a_file_starts_something(files: list[Path]) -> bool:
    return any(_STARTS_A_PROGRAM.search(path.read_text(encoding="utf-8", errors="replace")) for path in files)


def findings(repo_root: str | Path, result: Any) -> list[str]:
    """The one finding for the suite's author when most tests were refused a connection; [] otherwise. Never raises."""
    try:
        from app.acceptance import suite
        from app.acceptance.regression_contract import seeded

        if not seeded(repo_root):
            return []
        tests = [t for t in getattr(getattr(result, "report", None), "tests", None) or () if t.outcome != "skipped"]
        refused = [t for t in tests if t.outcome == "failed" and _NOTHING_LISTENING.search(t.message or "")]
        if not tests or len(refused) * 2 <= len(tests):
            return []
        if suite.is_locked(repo_root) and _a_file_starts_something(list(suite.suite_files(repo_root))):
            return []
        where = suite.location(repo_root)
        folder = "/".join(part for part in (where or ()) if part) or "the suite's folder"
        return [
            f"{len(refused)} of the suite's {len(tests)} tests were refused a connection: nothing in `{folder}/` starts "
            "the product, which was delivered before this run and runs. The suite starts it itself and never expects "
            "it to be listening already: one shared fixture starts it the way the brief or its start script says, on "
            "a free port it picks (`PORT`), with its data in a new empty folder each time (`DATA_DIR`), waits until it "
            "answers, hands the tests its address and stops it at the end. Where the project setup already gives the "
            "tests such a fixture, every test takes its address from that one."
        ]
    except Exception:  # noqa: BLE001 - a check that cannot answer says nothing
        logger.debug("Could not tell whether the suite reaches the product", exc_info=True)
        return []


__all__ = ["findings"]
