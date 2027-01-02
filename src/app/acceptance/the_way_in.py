"""A locked test that wants a token on the very route that gives one (M2.8).

Measured on a part of a brief built in parts: "every other request ... without a valid token answers 401" became a
criterion of its own, cut off from the lines it refers back to, and its test listed the sign-up route among those that
must refuse a caller without a token. The product answered 201, as the brief's line for that route says; ten fixes
could not close it, two were put back for breaking sign-up, and the run ended not deliverable with 37 of 38 tests
passing. Nobody could ever sign up to get the token it asked for.

So a test that failed wanting a 401 where the product answered a success is the test's fault when its failure names an
account's way in - a route to sign up, sign in or renew - and a criterion gives that route that very success and no 401.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: The last word of a route nobody can hold a token for yet.
_WAY_IN = frozenset({"register", "registration", "signup", "sign-up", "login", "log-in", "signin", "sign-in", "refresh"})
_A_ROUTE = re.compile(r"\b(POST|PUT|GET)[`\s]+(/[A-Za-z0-9_\-./]+)")
#: A runner's words for the status a check wanted and the one it got: `Expected: 401 ... Received: 201`, `201 == 401`.
_WANTED_401 = (
    re.compile(r"Expected[^\n]*?\b401\b[\s\S]{0,80}?(?:Received|Actual|got|but was)[^\n]*?\b(2\d\d)\b", re.I),
    re.compile(r"\b(2\d\d)\s*(?:==|!=|!==|===)\s*401\b"),
    re.compile(r"\b401\s*(?:==|!=|!==|===)\s*(2\d\d)\b"),
)


def _answered(message: str) -> str:
    """The success the product answered where the test wanted a 401, or ""."""
    return next((found.group(1) for pattern in _WANTED_401 if (found := pattern.search(message))), "")


def _ways_in(text: str) -> set[tuple[str, str]]:
    return {(method, path.rstrip("./")) for method, path in _A_ROUTE.findall(text or "")
            if path.rstrip("./").rsplit("/", 1)[-1].lower() in _WAY_IN}


def findings(repo_root: str | Path, result: Any) -> list[str]:
    """One finding for each such test, for the suite's author; [] when none. Never raises."""
    try:
        from app.acceptance import suite

        said = [str(criterion.text) for criterion in suite.criteria(repo_root)]
        found = []
        for test in getattr(getattr(result, "report", None), "tests", None) or ():
            status = _answered(str(test.message or "")) if test.outcome == "failed" else ""
            if not status:
                continue
            for method, path in sorted(_ways_in(str(test.message))):
                line = next((text for text in said if (method, path) in _ways_in(text)
                             and re.search(rf"\b{status}\b", text) and not re.search(r"\b401\b", text)), "")
                if line:
                    found.append(
                        f"`{test.name}` wants `{method} {path}` refused with 401 when no token is sent, and the brief "
                        f"gives that route {status} and no 401: \"{' '.join(line.split())[:300]}\". It is how a caller "
                        "gets in before holding any token, so it is not one of the routes that need one. Take that "
                        "route out of the ones this test expects refused, and keep the others.")
                    break
        return found
    except Exception:  # noqa: BLE001 - a check that cannot answer says nothing
        logger.debug("Could not check the routes a caller gets in by", exc_info=True)
        return []


__all__ = ["findings"]
