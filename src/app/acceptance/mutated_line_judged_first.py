"""Before a test is written for a deliberate change, the line it changes is checked against what the product was asked for.

A mutation finding (`app.acceptance.mutation_guided`) says the product is right and its tests are weak, and asks for a
test that passes on the code as it is. When the line is wrong, that test holds the product to the fault. Measured on a
finished program whose hidden tests all passed: the written test asserted that one unreadable folder stops the work,
where the program's own README says it goes on, and the finding was counted as fixed.

With `MUTATED_LINE_JUDGED_FIRST` on, the fixer first reads what the README and the specification say of what the line
decides. Where the line does otherwise, it mends the product, adds a test of what they say, and says so in a decision
that begins `The line was wrong:`. The harness believes the tests, not the decision: settled only if a unit test that
passes now fails with the changed file put back as it was before the fix. A fix that breaks a test that passed is still
reverted like any other (`engineering.after_a_fix`).

A switch, off: whether a line is wrong is a model's judgement, and the finding's fixer may then change the product.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Callable

from app.switches import declare_switch, is_on, switch_fired

logger = logging.getLogger(__name__)

NAME = "MUTATED_LINE_JUDGED_FIRST"
#: `MUTATED_LINE_JUDGED_FIRST` set to on or off overrides this.
ON_BY_DEFAULT = False
#: How the fixer's request opens with the switch on.
SAYS = "First check that the line itself is right"
_WRONG = re.compile(r"^\W*the line was wrong\W*[:\-]\s*(?P<why>.+)$", re.I | re.S)

ASKED = (
    f"{SAYS}: read what the product's README and its specification say of what that line decides. A test must hold the "
    "product to what they say, never to what the code happens to do.\n"
    "If the line does otherwise, the product is wrong: change it to do what they say, add a unit test that checks what "
    "they say, name the test in your `tests` field, and write one decision that begins `The line was wrong:` and "
    "quotes the sentence it goes against. The harness then puts the old file back for one run of the unit tests: the "
    "finding is settled only if your test fails with it and passes without it.\n"
    "If they agree with the line, or say nothing of it, the product is not wrong here and no product file changes: "
)


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


def wrong_because(fix_result: Any) -> str:
    """Why the fixer says the line was wrong; "" when it does not, or the switch is off."""
    if not enabled():
        return ""
    for said in getattr(fix_result, "decisions", None) or []:
        found = _WRONG.match(str(said or ""))
        if found:
            return " ".join(found["why"].split())[:400]
    return ""


def settled(root: str | Path, defect: Any, base: str, *, run_unit: Callable[[], Any] | None = None) -> bool | None:
    """Whether a unit test that passes now fails with the finding's file as it was at commit `base`.

    None when that cannot be told: the fix did not change the file, or no unit test passes. Never raises; the file is
    always put back."""
    from app import ci
    from app.acceptance import mutation, mutation_guided

    root = Path(root)
    try:
        site = mutation_guided.site_of(defect)
        if site is None or not base or site["file"] not in ci.changed_since(root, base):
            return None
        shown = ci._git(root, "show", f"{base}:{site['file']}")  # noqa: SLF001 - the workspace's own git
        if shown is None or shown.returncode != 0:
            return None
        run_unit = run_unit or (lambda: mutation_guided._run_the_unit_tests(root))
        now = mutation_guided._passing(run_unit())
        if not now:
            return None
        original = mutation._journal_before_writing(root, root / site["file"])
        try:
            (root / site["file"]).write_text(shown.stdout, encoding="utf-8")
            mutation._seen_as_new(root / site["file"], mutation._modified_at(root / site["file"]))
            before = mutation_guided._passing(run_unit())
        finally:
            mutation._restore_and_close_the_journal(root, root / site["file"], original)
        # The run left behind measured the product as it is.
        run_unit()
        if before is None:
            return None
        switch_fired(NAME, "a wrong line was mended and its test measured against the old file")
        return bool(now - before)
    except Exception:  # noqa: BLE001 - unmeasured is not settled
        logger.debug("Could not measure a mended line against the old file", exc_info=True)
        return None


__all__ = ["ASKED", "NAME", "ON_BY_DEFAULT", "SAYS", "enabled", "settled", "wrong_because"]


declare_switch("MUTATED_LINE_JUDGED_FIRST", "Unit test signal", signal=SAYS, review_by="2027-02-15")
