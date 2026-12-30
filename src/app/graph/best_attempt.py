"""A sprint that is planned again starts from the best product it has had, not the worst (behind `KEEP_THE_BEST_ATTEMPT`).

Measured on a small-model run: a sprint's first attempt ended at 14 of 18 acceptance criteria passing, remediation was
exhausted, the sprint was planned again, and the new drafting rewrote working files. The next rounds measured 0 of 18
with no test reaching the product, and every attempt after it started from that. Nothing in the run kept the 14.

Each round that passes more acceptance tests than any before it is committed and remembered. When a sprint is about
to be planned again (or escalated) and the product now passes at least `MARGIN` fewer tests than that best, the
product's files are put back as they were at the best commit - except the locked suite and the harness's own files -
so the next attempt, or the person the run escalates to, finds the best product, not the last. Off, nothing changes.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.observability.degraded import degraded
from app.switches import BUILT, declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file turns it on.
ON_BY_DEFAULT = False

#: How many acceptance tests fewer than the best counts as worse: one test is noise.
MARGIN = 2

_FILE = ".harness/best-attempt.json"


def enabled() -> bool:
    return is_on("KEEP_THE_BEST_ATTEMPT", ON_BY_DEFAULT)


def _read(root: Path) -> dict[str, Any]:
    try:
        data = json.loads((root / _FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _passed_now(root: Path) -> int | None:
    """The acceptance tests passing in the suite's last run, or None when it has not run."""
    from app.acceptance import suite

    result = suite.last_result(root) or {}
    if not result.get("ran"):
        return None
    # A product its user cannot start is never the best, however many tests its suite's own way of starting it passes.
    if str(result.get("problem") or "").startswith(suite.PRODUCT_DID_NOT_START):
        return None
    return int(result.get("passed") or 0)


def _passed_for_a_put_back(root: Path) -> tuple[int | None, bool]:
    """(the acceptance tests passing now as a put-back counts them, whether the product did not start) (LF.1900).

    `_passed_now` says None for a product its user cannot start: right for the best, which such a product never is,
    and wrong for a put-back, which then saw nothing measured and did nothing. Measured on one run: a re-planned
    sprint's work order rewrote a service that passed every criterion, the product stopped starting (no test ran),
    every measurement after it read None, and the best attempt was not put back for over half an hour, while another
    run whose product still started (3 of 18) had its best back at once. A product that does not start passes none.
    """
    from app.acceptance import suite

    result = suite.last_result(root) or {}
    if result.get("ran") and str(result.get("problem") or "").startswith(suite.PRODUCT_DID_NOT_START):
        return 0, True
    return _passed_now(root), False


def _the_suite(root: Path) -> int:
    """How many tests the suite's last run held: a count of passing tests compares only within one suite's size.

    The count, not the files' text: a repair that reworded a test leaves a fair comparison, and one that added or
    dropped tests (or a later sprint's suite) does not.
    """
    from app.acceptance import suite

    result = suite.last_result(root) or {}
    return int(result.get("passed") or 0) + int(result.get("failed") or 0)


def _best(root: Path) -> dict[str, Any]:
    """The record of the best, or {} when it was made against a suite of another size than the one run now.

    Found in a code review: the record was never reset, so after a suite repair changed the test count, or in a
    later sprint whose suite holds more tests, a raw count from another suite decided whether to put files back.
    """
    best = _read(root)
    # A run that reported no test at all - a product that did not start (LF.1900) - is the same suite measuring
    # nothing, not a suite of another size.
    size = _the_suite(root)
    if best and best.get("tests") and size and best.get("tests") != size:
        return {}
    return best


def product_files_changed_since_the_best(root: str | Path) -> list[str]:
    """The files that differ from the best attempt, the most changed first; [] with no record. Never raises.

    What a fixer is given when a test the best product passed now fails and no file of the product is named.
    """
    try:
        from app import ci

        root = Path(root)
        commit = str(_best(root).get("commit") or "")
        if not commit:
            return []
        shown = ci._git(root, "diff", "--numstat", "--relative", commit, "--", ".")
        if shown is None or shown.returncode != 0:
            return []
        rows = [line.split("\t", 2) for line in str(shown.stdout or "").splitlines()]
        sized = [(int(added) + int(removed), path) for added, removed, path in (r for r in rows if len(r) == 3)
                 if added.isdigit() and removed.isdigit() and not path.startswith(".harness/")]
        return [path for _, path in sorted(sized, key=lambda item: (-item[0], item[1]))]
    except Exception as error:  # noqa: BLE001 - the files the failure itself names are used instead
        degraded("best_attempt.read", error)
        return []


def better_than_now(root: str | Path) -> dict[str, Any]:
    """The record of the best product when it passed more acceptance tests than the product does now; {} otherwise.

    Deep review 2026-11-18 (F4a): a run cancelled mid-round, or stopped before the best was put back, can hold a worse
    product than its best one, and a person taking away a run that did not finish wants the best. Reads the record
    whatever the switch says now (a record exists only if it was on). Never raises.
    """
    try:
        root = Path(root)
        best = _best(root)
        if not best or not str(best.get("commit") or ""):
            return {}
        now = _passed_now(root)
        if now is not None and now >= int(best.get("passed") or 0):
            return {}
        return dict(best)
    except Exception as error:  # noqa: BLE001 - the product as it stands is offered instead
        degraded("best_attempt.read", error)
        return {}


def forget(root: str | Path) -> None:
    """Drop the record of the best: a new sprint starts its own (called at the sprint's advance). Never raises."""
    try:
        (Path(root) / _FILE).unlink(missing_ok=True)
    except OSError:
        logger.debug("Could not drop the best-attempt record", exc_info=True)


def note(root: str | Path) -> None:
    """Remember the product as it stands when it passes at least as many acceptance tests as any before. Never raises.

    A tie keeps the newer product: found in a code review, a tie kept the oldest commit, so a put-back threw away
    every later change that passed as many tests (unit-test and review-finding fixes among them).
    """
    if not enabled():
        return
    try:
        from app import ci

        root = Path(root)
        passed = _passed_now(root)
        best = _best(root)
        if passed is None or (best and passed < int(best.get("passed") or 0)):
            return
        commit = ci.commit(root, f"Best attempt so far: {passed} acceptance tests pass")
        if not commit:
            return
        # Which tests and criteria it passed, so a stop can tell whether it holds all an accepted sprint proved
        # (LF.2401, `partial_delivery`).
        from app.acceptance import suite
        from app.graph.accepted_sprints import passed_criteria, passed_tests

        saved = suite.last_result(root) or {}
        (root / _FILE).parent.mkdir(parents=True, exist_ok=True)
        (root / _FILE).write_text(
            json.dumps({"passed": passed, "commit": commit, "tests": _the_suite(root),
                        "passing": passed_tests(saved), "criteria": passed_criteria(saved)}) + "\n", encoding="utf-8")
    except Exception as error:  # noqa: BLE001 - a record of the best is never worth a failed round
        degraded("best_attempt.note", error)


def after_a_redraft(root: str | Path, *, test_round: int, replans: int) -> str:
    """At the first measurement of a re-planned sprint: put the best product back if the redraft left it clearly worse.

    Measured on three runs in one night: a re-plan's redraft took a product from 14 of 18 criteria to 0, from 17 to 12,
    and from 4 tests to 0. Putting the best back only at the next re-plan cost a whole round of fixers on the wreck.
    A redraft is a gamble that sometimes pays (one took a product from 1 to 12 criteria); a bad one is undone at its
    first measurement and the sprint is planned again. Returns what was done, or "" (not a re-plan's first round, no
    clear drop, or off), in which case the round goes on as it does.
    """
    if not ((test_round == 0 and replans > 0) or _the_head_is_a_batch(root)):
        return ""
    return restore_if_worse(root)


def _the_head_is_a_batch(root: str | Path) -> bool:
    """Whether the last commit is a batch of work orders: this measurement is its first.

    A re-plan is not the only redraft. Measured on one run: a milestone review's revision (five findings) was a
    batch at round 4 of an attempt with no re-plan; it took a green product from 16 acceptance tests to 4, the best
    stayed on record unused, twelve per-defect fixes could not reach the cause, and only the next re-plan put the
    best back. The first measurement after any batch is judged the same way.
    """
    try:
        from app import ci

        done = ci._git(Path(root), "log", "-1", "--format=%s")
        return bool(done) and done.returncode == 0 and done.stdout.strip().startswith("Work orders:")
    except Exception:  # noqa: BLE001 - a record that cannot be read undoes nothing
        return False


def _kept(path: str, locked: set[str]) -> bool:
    """Whether a path stays as it is: the locked suite, the harness's own files, what git ignores anyway."""
    parts = Path(path).parts
    return path in locked or ".harness" in parts or ".git" in parts or "node_modules" in parts


def restore_if_worse(root: str | Path, *, margin: int = MARGIN) -> str:
    """Put the product back to its best commit when it passes `margin` fewer acceptance tests now; what was done, or "". Never raises."""
    if not enabled():
        return ""
    try:
        from app import ci
        from app.acceptance import suite

        root = Path(root)
        best = _best(root)
        now, did_not_start = _passed_for_a_put_back(root)
        if not best or now is None or int(best.get("passed") or 0) - now < margin:
            return ""
        best_commit = str(best.get("commit") or "")
        current = ci.commit(root, "Before the best attempt is put back")
        changed = ci._git(root, "diff", "--name-only", best_commit, current, "--", ".", ":(exclude)docs")
        if changed is None or changed.returncode != 0:
            return ""
        locked = {str(path.relative_to(root)) for path in suite.suite_files(root) if path.is_relative_to(root)}
        paths = [line.strip() for line in changed.stdout.splitlines() if line.strip() and not _kept(line.strip(), locked)]
        if not paths or not ci.restore_paths(root, best_commit, paths):
            return ""
        ci.commit(root, f"Put back the best attempt ({best['passed']} acceptance tests passed; {now} did)")
        # What the harness decides next (which criteria still fail, whether more than half the product is
        # undelivered) reads the suite's last saved result. That was the wrecked product's: a run was stopped for
        # 21 failing criteria with its best product, 12 of them passing, already back on disk.
        try:
            suite.run(root)
        except Exception as error:  # noqa: BLE001 - the restore stands; the next measurement corrects the record
            degraded("best_attempt.measure_after_restore", error)
        said = (f"The product passes {now} acceptance tests now"
                + (" (it did not start for the suite)" if did_not_start else "")
                + f" and passed {best['passed']} at its best; {len(paths)} file(s) were put back as they were then.")
        logger.warning(said)
        return said
    except Exception as error:  # noqa: BLE001 - the sprint is planned again as it would have been
        degraded("best_attempt.restore", error)
        return ""


def keep_on_a_replan_enabled() -> bool:
    return is_on("KEEP_THE_BEST_ON_A_REPLAN", False)


class _KeepOnAReplan:
    """`KEEP_THE_BEST_ON_A_REPLAN` as the switch registry reads one: off in code, the compose file turns it on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A re-plan's redraft leaves alone the planned files the best product already has as they are, "
                   "instead of rewriting every file and wrecking a product that partly works (LF.295, LF.312).")

    @staticmethod
    def enabled() -> bool:
        return keep_on_a_replan_enabled()


keep_on_a_replan_switch = _KeepOnAReplan()


#: The re-plan from which a product under half the suite keeps its files too.
AFTER_A_FULL_REDRAFT = 2


def files_the_best_attempt_already_has(root: str | Path, paths: list[str], *, replans: int) -> set[str]:
    """The planned files a re-plan's redraft should leave as they are; empty when off or not a re-plan (behind `KEEP_THE_BEST_ON_A_REPLAN`).

    Measured over a day of small-model runs: a re-plan redrafted every planned file, and the best-attempt undo had
    to put the product back in about half the runs (16 tests to 15, 7 to 0, 3 to 0, 24 to 23), each time after a whole
    test round on the wreck. On a re-plan whose best product passes at least half of the suite, a planned file that
    is still exactly as it was in that best product is not drafted again; new files and changed files are. A product
    that passes less than half keeps the full redraft, which has sometimes paid (1 criterion to 12).
    """
    if not keep_on_a_replan_enabled() or replans < 1 or not paths:
        return set()
    try:
        from app import ci
        from app.acceptance import suite

        root = Path(root)
        best = _best(root)
        passed = int(best.get("passed") or 0)
        commit = str(best.get("commit") or "")
        last = suite.last_result(root) or {}
        total = int(last.get("passed") or 0) + int(last.get("failed") or 0)
        # Under half the suite the first re-plan redrafts whole, which has paid; from the second on one full redraft
        # has been tried. Measured on a small-model run: at 4 of 11 two re-plans in a row redrafted every file, each
        # fell to 0, and the run was stopped with the undo putting 3 files back each time.
        if passed <= 0 or not commit or total <= 0 or (passed * 2 < total and replans < AFTER_A_FULL_REDRAFT):
            return set()
        # The product as it stands, when it passes as many tests as the best: its files are the best files, whatever
        # the fixers changed since that commit. Measured: a re-plan at 8 of 9 tests kept one file - the fixers had
        # improved the others since the best commit - redrafted five, and the product fell to 2 of 10.
        as_good_now = int(last.get("passed") or 0) >= passed
        kept: set[str] = set()
        for path in paths:
            if not (root / path).is_file():
                continue
            # What the scaffold wrote is no attempt's work. Measured on one run: the page stayed the scaffold's empty
            # one, a re-plan's work order to build it was recorded as done, and the page's tests failed for an hour.
            last = ci._git(root, "log", "-1", "--format=%s", "--", path)
            if last is not None and str(last.stdout or "").startswith("Scaffold:"):
                continue
            if as_good_now:
                kept.add(path)
                continue
            same = ci._git(root, "diff", "--quiet", commit, "--", path)
            if same is not None and same.returncode == 0:
                kept.add(path)
        if kept:
            logger.info("A re-plan leaves %d file(s) as the best attempt had them (%d of %d tests passed)",
                        len(kept), passed, total)
        return kept
    except Exception:  # noqa: BLE001 - the redraft goes on as it always did
        logger.debug("Could not tell which files the best attempt has", exc_info=True)
        return set()


declare_switch("KEEP_THE_BEST_ATTEMPT", BUILT)
declare_switch("KEEP_THE_BEST_ON_A_REPLAN", BUILT, reader="keep_on_a_replan_switch")
