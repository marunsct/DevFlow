"""A failing locked test is judged against the brief at the first run after a build, before any fixer (LF.2577).

Behind `LOCKED_TEST_JUDGED_AT_ITS_FIRST_FAILURE`. Measured over 161 small runs: 61% of the failing locked tests a
dispute was shown were ruled wrong, in 77 runs, and the median wait from the first run on a built product to the first
such ruling was 22 minutes, spent partly on fixers bending a product to a wrong test. A test cannot be run against a
right product before one exists, so its lock is confirmed only when one does.

It is the same judge (`acceptance_dispute`), asked earlier:

- `before_the_fixer`, where a round would send a defect's first fixer: once in an attempt, when a locked test the defect
  fails was never judged as it stands. The judge sees what any dispute shows. Nothing is held while the product does
  not start, and this judgement does not use up the attempt's one dispute, which later evidence may still need.
- `keep` what each dispute judged: the test's own code, its failure, and the product's files without the suite's.
  `not_judged_yet` leaves out of every later dispute a failing test judged on that same product with that same failure. A
  ruling refused for its quotation judged nothing.
- a test that fails in its own code goes back to its author unjudged (`app.acceptance.failed_in_its_own_code`).

Never raises: on any doubt the fixer is sent, or the test is judged, as before.
"""
from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import Any, Iterable, Sequence

from app.switches import declare_switch, switch_fired

logger = logging.getLogger(__name__)

NAME = "LOCKED_TEST_JUDGED_AT_ITS_FIRST_FAILURE"
#: The switch set to on or off overrides this; off until measured.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("At the first run of the locked suite after a build, its failing tests are judged against the brief before "
               "any fixer is sent, once in an attempt and beside the attempt's own dispute; a test that fails in its own "
               "code goes back to its author unjudged, and no test is judged twice on the same product with the same "
               "failure. Off until measured.")

#: Kept beside the rulings: each judged test's marks, and the attempts judged at their first run.
JUDGED = "judged"
ATTEMPTS = "judged_at_first_failure"
MOST_KEPT = 12

#: Said to the judge; a judge-facing rule, so it is tested for its words.
REASON = (
    "These locked tests fail in the first run of the suite on a product just built. No fix has been tried for them yet, "
    "and nothing so far says whether the test or the product is wrong: until now there was no product to run the "
    "tests against. Work out from the brief what each test should expect, from the values the test itself sets up, and "
    "compare that with what it does expect. Name the test when the two differ, or when it asks for something neither the "
    "brief nor its criterion states. Otherwise the product is wrong: leave the test out, and it goes to a fixer.")
#: What the request says of the tests it shows, where a dispute says they failed through every round.
HEADING = "The locked tests that fail in the first run after a build"

_VARIES = re.compile(r"[\w-]*\d[\w-]*")
_APPENDED = re.compile(r"\n--- ")


def enabled() -> bool:
    from app.switches import is_on

    return is_on(NAME, ON_BY_DEFAULT)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]


def _the_product(root: str | Path) -> str:
    """The product's files without the locked suite's, which a repair changes; "" when git cannot say."""
    from app.acceptance import suite, unstable

    folder = suite.directory(root)
    besides = (folder.resolve().relative_to(Path(root).resolve()).as_posix(),) if folder is not None else ()
    return unstable.fingerprint(root, besides=besides)


def _marks(root: str | Path, name: str, message: str, product: str, bodies: dict[str, str]) -> dict[str, str]:
    from app.acceptance import suite

    # A port, an id or a date is not the same twice; on one product, the rest says whether the failure is.
    failure = _VARIES.sub("#", _APPENDED.split(str(message or ""), 1)[0])
    return {"code": _digest((suite._the_body_of(name.rsplit(" \u203a ", 1)[-1], bodies) or "").strip()),  # noqa: SLF001
            "failure": _digest(" ".join(failure.split())), "product": product}


def _key(name: Any) -> str:
    from app.ci import stable

    return stable(str(name))


def _bodies(root: str | Path) -> dict[str, str]:
    from app.acceptance import suite

    return suite.test_bodies(root)


def not_judged_yet(root: str | Path, failing: Sequence[tuple[str, str, str]],
                   besides: Iterable[str] = ()) -> list[tuple[str, str, str]]:
    """`failing` without each test a dispute judged as it stands, on this same product, with this same failure; one of
    `besides` (the tests a dispute is held for on other evidence, by title) stays. All of it when off."""
    if not enabled():
        return list(failing)
    try:
        from app.graph.locked_test_judged_first import _read, title_of

        judged = _read(root).get(JUDGED) or {}
        product = _the_product(root) if judged and failing else ""
        if not product:
            return list(failing)
        kept_in, bodies = {title_of(name) for name in besides}, _bodies(root)
        return [item for item in failing if title_of(item[0]) in kept_in
                or _marks(root, item[0], item[2], product, bodies) not in (judged.get(_key(item[0])) or [])]
    except Exception:  # noqa: BLE001 - judged as before
        logger.debug("Could not read which locked tests were judged", exc_info=True)
        return list(failing)


def keep(root: str | Path, failing: Sequence[tuple[str, str, str]], shown: Sequence[str],
         refused: Iterable[str] = ()) -> None:
    """Keep that a dispute judged each failing test it was `shown`, but those whose ruling was `refused`; nothing when
    off."""
    if not enabled():
        return
    try:
        from app.graph.locked_test_judged_first import _read, _write, title_of

        product, bodies = _the_product(root), _bodies(root)
        out = {title_of(name) for name in refused}
        data = _read(root)
        judged = dict(data.get(JUDGED) or {})
        for name, _, message in failing:
            if name in shown and title_of(name) not in out and "missing from locked suite" not in name:
                marks = _marks(root, name, message, product, bodies)
                judged[_key(name)] = [*(m for m in judged.get(_key(name)) or [] if m != marks), marks][-MOST_KEPT:]
        data[JUDGED] = judged
        _write(root, data)
    except Exception:  # noqa: BLE001 - not kept: a later dispute may judge it again
        logger.debug("Could not keep which locked tests a dispute judged", exc_info=True)


def is_one(reason: Any) -> bool:
    """Whether a dispute held for `reason` is the one at the first run after a build."""
    return str(reason or "").startswith(REASON)


def before_the_fixer(state: Any, cycle: Any, index: int,
                     failing: Sequence[tuple[str, str, str]]) -> dict[str, Any] | None:
    """The update holding the dispute before the first fixer of defect `index`, whose failing locked tests are
    `failing`; None when off, when this attempt's was held, or when each was judged as it stands."""
    if not failing or not enabled():
        return None
    try:
        from app.acceptance import suite
        from app.graph import start_first
        from app.graph.locked_test_judged_first import _may_be_held, _note, _read, _to_the_dispute, _write, title_of
        from app.graph.workflow import _this_attempt
        from app.sprint import failed_fix_tries

        root = state["repository"].root_path
        data, attempt = _read(root), _this_attempt(state)
        if attempt in (data.get(ATTEMPTS) or []) or failed_fix_tries(cycle, index) or start_first.held_back(cycle.defects):
            return None
        judged, bodies = data.get(JUDGED) or {}, _bodies(root)
        fresh = [name for name, _, message in failing
                 if not suite.failed_because_the_product_did_not_start(message)
                 and _marks(root, name, message, "", bodies)["code"]
                 not in {m.get("code") for m in judged.get(_key(name)) or []}]
        if not fresh or not _may_be_held(state, fresh):
            return None
        data[ATTEMPTS] = [*(data.get(ATTEMPTS) or []), attempt]
        _write(root, data)
        titles = ", ".join(title_of(name) for name in fresh)
        _note(state, f"defect_fix_{state.get('test_round', 0)}_{index}", cycle.defects[index], index,
              f"first failure after a build: {titles}")
        switch_fired("LOCKED_TEST_JUDGED_AT_ITS_FIRST_FAILURE", "failing locked tests judged before the first fixer")
        logger.warning("The locked test(s) %s fail in the first run after a build; judged before any fixer is sent", titles)
        return _to_the_dispute(state, REASON)
    except Exception:  # noqa: BLE001 - the fixer is sent, as before
        logger.debug("Could not judge a locked test at its first failure", exc_info=True)
        return None


def in_their_own_code(root: str | Path, result: Any, named: Sequence[str]) -> list[str]:
    """The findings of the tests that fail in their own code, for the round's repair; [] when off."""
    if not enabled():
        return []
    from app.acceptance import failed_in_its_own_code

    found = failed_in_its_own_code.findings(root, result, named)
    if found:
        switch_fired("LOCKED_TEST_JUDGED_AT_ITS_FIRST_FAILURE", "a test that fails in its own code sent back unjudged")
    return found


__all__ = ["HEADING", "NAME", "ON_BY_DEFAULT", "REASON", "before_the_fixer", "enabled", "explanation",
           "in_their_own_code", "is_one", "keep", "not_judged_yet"]


declare_switch(NAME, "Suite disputes", review_by="2027-01-20")
