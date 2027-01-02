"""The locked tests that fail on a call their own code gets wrong, which no product can answer (LF.2578).

Read only with `LOCKED_TEST_JUDGED_AT_ITS_FIRST_FAILURE` on. Measured on one run: a test passed a body to a function of
its HTTP client that takes none, and died before any request was made. No check before the build could reach the line,
`suite.what_the_failure_shows_of` knows only calls to the suite's own helpers, and the test went to fixers and then to
a judgement. Such a test goes back to its author as it is, by the repair a round already sends for.

What is read: an error that says a call does not fit the function it calls, raised at a line of the suite's own files
(where a caller's wrong call is raised), to a function neither the product nor an unpacked answer of it decides. Any
doubt leaves the test to the judge. Never raises.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Sequence

logger = logging.getLogger(__name__)

_A_CALL_THAT_DOES_NOT_FIT = re.compile(
    r"^E\s+TypeError: (?P<callee>[A-Za-z_][\w.]*)\(\) (?:takes|missing \d+ required|got an unexpected keyword|"
    r"got multiple values)", re.M)
#: The line of the test the runner points at, and arguments unpacked from a value: the product's answer may be in it.
_THE_LINE = re.compile(r"^>\s+(.+)$", re.M)
_UNPACKED = re.compile(r"[(,]\s*\*{1,2}\s*[A-Za-z_(\[{]")
#: Where the runner's own words end and what the harness appended begins.
_APPENDED = re.compile(r"\n--- ")
_MOST_BYTES = 400_000


def _raised_in_the_suite(root: str | Path, said: str) -> bool:
    from app.acceptance import first_failing_step, suite

    file = first_failing_step.where_it_threw(said).rpartition(":")[0]
    return bool(file) and file in {path.name for path in suite.suite_files(root)} \
        and not suite.raised_in_a_product_file(root, said)


def _the_product_defines(root: str | Path, callee: str) -> bool:
    """Whether a file outside the suite defines a function or a class of any part of the name `callee`."""
    from app.acceptance import suite
    from app.stacks import contract, custom_setup

    names = [part for part in callee.split(".") if part and not part.startswith("__")]
    if not names:
        return True
    defines = re.compile(rf"\b(?:def|class)\s+(?:{'|'.join(map(re.escape, names))})\b"
                         rf"|\b(?:{'|'.join(map(re.escape, names))})\s*(?::[^=\n]+)?=(?!=)")
    project = Path(root) / str((contract.read(root) or {}).get("project") or "")
    own = {path.resolve() for path in suite.suite_files(root)}
    left_out = {".harness"} | custom_setup.NOT_THE_PRODUCT | custom_setup.BUILT_BY_NAME
    for path in project.rglob("*.py"):
        if path.resolve() in own or left_out & set(path.relative_to(project).parts):
            continue
        if path.stat().st_size <= _MOST_BYTES and defines.search(path.read_text(encoding="utf-8", errors="replace")):
            return True
    return False


def findings(root: str | Path, result: Any, named: Sequence[str] = ()) -> list[str]:
    """One finding for each failing test of `result` that a call of its own code fails, whatever is built; none for a
    test `named` already names."""
    found: list[str] = []
    try:
        for test in getattr(getattr(result, "report", None), "tests", None) or []:
            said = _APPENDED.split(str(test.message or ""), 1)[0]
            call = _A_CALL_THAT_DOES_NOT_FIT.search(said) if test.outcome == "failed" else None
            if call is None or any(f"`{test.name}`" in str(item) for item in [*named, *found]):
                continue
            line = (_THE_LINE.findall(said) or [""])[-1]
            if _UNPACKED.search(line) or not _raised_in_the_suite(root, said) or _the_product_defines(
                    root, call.group("callee")):
                continue
            wrong = call.group(0).removeprefix("E").strip()
            full = next((text.strip()[1:].strip() for text in said.splitlines() if wrong in text), wrong)
            found.append(
                f"`{test.name}` fails because of an error in the test's own code, not because the product is unbuilt: "
                f"its line `{line.strip()[:200]}` raises `{full[:200]}`, a call the function it calls does not accept, "
                "before the product is asked anything there. Fix the call so that the test can pass once the product works.")
    except Exception:  # noqa: BLE001 - the judge reads them, as before
        logger.debug("Could not read which tests fail in their own code", exc_info=True)
    return found


__all__ = ["findings"]
