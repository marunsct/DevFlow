"""A locked test that passes alone and fails beside the rest of the suite, on the same product: whose fault it is.

The suite dispute runs each test it calls wrong on its own, in its own file, against a service that starts empty
(Initiative J.2), and until now a test that passed so stayed locked: "not unpassable". Measured on one run (a Go
service, three spec files on one shared service): the dispute ruled six tests wrong - each file counted ids for itself
from 1 and asserted the service gave those, while the notes of the files before it were already in the one store - saw
all six pass alone, and kept them locked. Fix stages and two re-plans then went at a product that was right, against
tests that fail only beside the rest of the suite; the round that sent the dispute had itself measured them as passing
alone (`unstable.py`).

Passing alone and failing in the whole suite, on a product unchanged in between, is measured order dependence. It has
two causes, and they are told apart by what the whole-suite run saw:

- the product itself failed there - a server error, a dropped connection, a service that stopped by itself: a product
  fault, a right test. It stays locked and the fixer is told, with the evidence, that the product breaks after what the
  earlier tests did to it (`what_it_tells_the_fixer`);
- the product answered, and the answer was not what the test assumed (another id, a record it never made, a longer
  list): a suite isolation fault. The test goes to QA's repair with the measurement (`repair_line`), as one cause under
  the reclassification cap, and the repair keeps every assertion its criterion makes.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Sequence

from app.stacks import contract

#: Where the product faults the last dispute measured are kept for the fixers.
FILE = f"{contract.HARNESS_DIR}/order-dependence.json"
_AN_ANSI_COLOUR = re.compile(r"\x1b\[[0-9;]*m")
#: A 5xx the product answered, as a runner prints it.
_A_5XX = re.compile(r"\b(?:Received|received|status(?: code)?|got|returned)\b\W{0,12}(5\d\d)\b")
#: The product went away under the test: what a client and the harness's service helper print then.
_THE_PRODUCT_WENT_AWAY = re.compile(
    r"ECONNREFUSED|ECONNRESET|EPIPE|socket hang up|other side closed|fetch failed|connection (?:refused|reset)"
    r"|the service this test started stopped by itself",
    re.I,
)
MOST_EVIDENCE_CHARACTERS = 300


def the_product_failed(message: str) -> str:
    """The line of a whole-suite failure that shows the product itself failing (a 5xx, a dropped connection, a service
    that stopped by itself), or "" when the product answered."""
    text = _AN_ANSI_COLOUR.sub("", str(message or ""))
    for line in text.splitlines():
        if _A_5XX.search(line) or _THE_PRODUCT_WENT_AWAY.search(line):
            return " ".join(line.split())[:MOST_EVIDENCE_CHARACTERS]
    return ""


def _what_it_saw(message: str) -> str:
    """The failure's assertion, in a few lines: what the whole-suite run measured."""
    text = _AN_ANSI_COLOUR.sub("", str(message or ""))
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    kept = [line for line in lines if re.match(r"(?:Error|Expected|Received|expect\()", line)][:4] or lines[:2]
    return "; ".join(kept)[:MOST_EVIDENCE_CHARACTERS]


def _the_failure_of(ruling: str, failing: Sequence[tuple[str, str, str]]) -> tuple[str, str]:
    """(the failing test's name, its whole-suite failure) a ruling is about; ("", "") when none is named in it."""
    named = [(name, message) for name, _, message in failing if name and str(name) in str(ruling)]
    return max(named, key=lambda item: len(item[0])) if named else ("", "")


#: A whole-suite failure a limit on how often one client may call refused.
_REFUSED_BY_A_LIMIT = re.compile(r"\b429\b|\btoo many requests\b", re.I)


def repair_line(ruling: str, message: str) -> str:
    """The ruling sent to QA's repair with what the harness measured. Starts as the ruling does, so it names its test."""
    saw = _what_it_saw(message)
    if _REFUSED_BY_A_LIMIT.search(_AN_ANSI_COLOUR.sub("", str(message or ""))):
        # Refused by a limit the files before it spent (LF.1896): measured on a medium run, 23 earlier tests answered
        # 429 once a later file signed in more, and the repair was told to read back ids.
        from app.acceptance.client_limits import SPEND_A_LIMIT_ONCE

        return (
            f"{str(ruling).rstrip()} Measured by the harness on the same product, with nothing changed in between: this "
            "test passed when its file ran alone, on a service of its own that started empty, and in the whole suite "
            "the product refused it for calling too often (429)" + (f" ({saw})" if saw else "") + ". The files "
            "before it spent a limit on how often one client may call. Repair how the suite spends that limit, not "
            "what any test checks: " + SPEND_A_LIMIT_ONCE
        )
    return (
        f"{str(ruling).rstrip()} Measured by the harness on the same product, with nothing changed in between: this "
        "test passed when its file ran alone, on a service of its own that started empty, and failed when the whole "
        "suite ran on one service that the files before it had already written to"
        + (f" ({saw})" if saw else "")
        + ". It depends on what ran before it. Repair the test, not what it checks: read back what the service "
        "answered - the id its create returned, its own records found by a value only it uses - instead of a value "
        "the test worked out for itself or expects of an empty store, and keep every assertion its criterion makes."
    )


def judged(rulings: Sequence[str], failing: Sequence[tuple[str, str, str]]) -> tuple[list[str], list[tuple[str, str]]]:
    """(the repair lines of the rulings at fault in the suite, (test name, evidence) of those at fault in the product).

    `rulings` are the dispute's lines for tests that passed alone on the product the suite measured them failing on;
    `failing` is (name, criterion, whole-suite failure) for each locked test the dispute was shown.
    """
    suite_faults: list[str] = []
    product_faults: list[tuple[str, str]] = []
    for ruling in rulings:
        name, message = _the_failure_of(ruling, failing)
        failed = the_product_failed(message)
        if failed:
            product_faults.append((name or str(ruling)[:200], failed))
        else:
            suite_faults.append(repair_line(ruling, message))
    return suite_faults, product_faults


def record_product_faults(repo_root: str | Path, faults: Sequence[tuple[str, str]]) -> None:
    """Keep the product faults the dispute measured, for the fixers; the last dispute's replace the ones before."""
    try:
        path = Path(repo_root) / FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"product_faults": {name: evidence for name, evidence in faults}}, indent=1),
                        encoding="utf-8")
    except OSError:
        pass


def _recorded(repo_root: str | Path) -> dict[str, str]:
    try:
        found = json.loads((Path(repo_root) / FILE).read_text(encoding="utf-8")).get("product_faults") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    return {str(name): str(evidence) for name, evidence in found.items()} if isinstance(found, dict) else {}


def what_it_tells_the_fixer(repo_root: str | Path, failed: Sequence[tuple[str, Any]]) -> str:
    """For failed tests (name, message) the last dispute measured as product faults, what the fixer is told; "" else."""
    try:
        recorded = _recorded(repo_root)
        if not recorded:
            return ""
        lines = []
        for name, _ in failed:
            evidence = next((said for test, said in recorded.items() if test and test in str(name)), "")
            if evidence:
                lines.append(
                    f"`{name}` passed when its file ran alone, on a service that started empty, and failed when the "
                    "whole suite ran, on the same product with nothing changed in between; there the product itself "
                    f"failed: {evidence}. The test is right. The product breaks after the requests the earlier tests "
                    "made, so it must go on answering correctly with every record they left in its store. Run the "
                    "whole suite to see it fail: its file alone passes."
                )
        return "\n".join(dict.fromkeys(lines))
    except Exception:  # noqa: BLE001 - the defect as before
        return ""


__all__ = ["FILE", "judged", "record_product_faults", "repair_line", "the_product_failed", "what_it_tells_the_fixer"]
