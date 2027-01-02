"""A defect raised from the locked suite closes when what raised it is measured gone, before any fixer is sent.

A defect of one criterion closes when its criterion passes. One raised for many tests at once - they stop at a step they
share, or are all refused with one answer - names no criterion in its words, and nor does "the product reports errors
while it loads". Measured: both were raised when nothing passed, the suite then passed 14 of 14, and each still went to a
fixer, came back "unverified", and counted as open when the sprint was planned again.

So such a defect is read by what it carries: the failing tests it was raised with (`Defect.evidence`), each passing in
the suite's last run; or the errors at load, of which that run reports none while every test passes.
"""
from __future__ import annotations

from typing import Any, Mapping

#: How the load-error defect opens (`acceptance_nodes.failing_due_defects`).
REPORTS_ERRORS_WHILE_IT_LOADS = "The product reports errors by itself while it loads, before any test touches it."


def why(defect: Any, saved: Mapping[str, Any]) -> str:
    """Why `defect` is settled by the suite's last run `saved`, or "". Pure."""
    if not saved.get("ran") or str(saved.get("problem") or "").strip():
        return ""
    from app.graph.engineering import SAME_PROBLEM_ELSEWHERE

    description = str(getattr(defect, "description", "") or "")
    if SAME_PROBLEM_ELSEWHERE in description:
        return ""  # other findings ride on it, which these tests say nothing of
    if description.startswith(REPORTS_ERRORS_WHILE_IT_LOADS):
        green = int(saved.get("passed") or 0) > 0 and not int(saved.get("failed") or 0)
        return "the whole suite passes and the product reports no error while it loads" \
            if green and not saved.get("runtime_problems") else ""
    from app.sprint.cause import a_failing_test

    evidence = [item for item in getattr(defect, "evidence", None) or [] if isinstance(item, Mapping)]
    names = [str(item["test"]) for item in evidence if item.get("test")]
    if not names or len(names) != len(evidence):
        return ""
    now: dict[str, set[str]] = {}
    for entry in {**(saved.get("criteria") or {}), **(saved.get("change_requests") or {})}.values():
        for test in (entry or {}).get("tests") or []:
            now.setdefault(a_failing_test(test.get("name"))["test"], set()).add(str(test.get("outcome") or ""))
    passing = all(now.get(name) == {"passed"} for name in names)
    return f"every acceptance test it was raised for passes now ({len(set(names))})" if passing else ""


__all__ = ["REPORTS_ERRORS_WHILE_IT_LOADS", "why"]
