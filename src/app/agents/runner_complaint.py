"""A finding against the runner the harness's own setup gave the acceptance suite.

A stack may name one runner for every test while the setup runs the acceptance suite on another. A reviewer then
reports the difference, and no fixer can act on it: the suite is locked and the stack document is the workflow's.
Measured: a run whose product passed every hidden test failed on this one finding, two re-plans changing nothing.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# All three, so that a finding about what a test reads or asserts is not taken for one about the runner.
_THE_ACCEPTANCE_SUITE = re.compile(r"\bacceptance\b", re.IGNORECASE)
_WHAT_THE_STACK_CHOSE = re.compile(r"\bstack\s+(?:did\s+not\s+choose|chose|names|selected|decided|records)\b", re.IGNORECASE)
_THE_RUNNER = re.compile(
    r"\btest(?:ing)?[\s-](?:runner|framework)\b|\brequest\s+fixture\b|@[\w.-]+/test\b|\bfor\s+both\s+suites\b",
    re.IGNORECASE)
# Another suite's runner is the stack's to choose.
_THE_UNIT_TESTS = re.compile(r"\bunit[\s-]tests?\b", re.IGNORECASE)


def is_against_the_setup_s_runner(text: str) -> bool:
    """Whether `text` reports the acceptance suite's runner as differing from the stack's."""
    said = " ".join(str(text or "").split())
    return bool(_THE_ACCEPTANCE_SUITE.search(said) and _WHAT_THE_STACK_CHOSE.search(said)
                and _THE_RUNNER.search(said)) and not _THE_UNIT_TESTS.search(said)


def without_complaints(defects: list[Any], repo_root: str | Path) -> list[Any]:
    """`defects` without those about the runner, where the harness's setup provides the acceptance run."""
    from app.stacks.contract import read

    if not (read(repo_root) or {}).get("acceptance_test"):
        return defects
    kept = [d for d in defects if not is_against_the_setup_s_runner(getattr(d, "description", ""))]
    if len(kept) < len(defects):
        logger.warning("%d finding(s) against the acceptance suite's runner, which the setup chose; not defects",
                       len(defects) - len(kept))
    return kept
