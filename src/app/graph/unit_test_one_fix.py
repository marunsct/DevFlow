"""A unit test that still fails on the product as it ships gets one fix before the release judges it (LF.2588).

Measured over 156 runs: of the twelve that shipped a unit test truly failing, four lost a hidden test, against eleven
of the other 144. Two of the tests named the very behaviour the product got wrong, and no fixer had been asked: a unit
test set aside beside a green locked suite (`unit_test_quarantine`) is not raised, and the rewrite beside a green suite
(`unit_tests_repaired`) may change the test file only, so a right test that caught a wrong product was never heard.

At release, once the locked suite and the build are green, each failing unit test file (at most `MOST_FILES`), one
moved out of the test folder when it was set aside included, is given to one fixer, once for each test in a run:

- either side may be wrong, and the fixer is told so with the brief: it corrects the test file, or names the product
  file to correct instead;
- only the product may be changed where the cause is the product's: the error is raised in its code, the test shows
  writes made at once failing, or the brief was ruled to support the test.

The harness's fix guard (`engineering.before_a_fix` / `after_a_fix`) puts back a change that breaks a passing test,
locked or not. A change is also put back when it could not be measured, when the file's failures did not fall
(`unit_tests_repaired.keeps`; for a change to the product alone, when no fewer unit tests fail in the whole run) or when a failing test was removed or skipped instead of passing. Which side was changed
is recorded, and a test changed to agree with the product is named in the release (`at_release`), so a reader can
judge it. What still fails is named first, as a known defect (`completion_verdict`). Nothing here names a language, a
framework or a runner.
"""
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from app.observability.degraded import degraded

logger = logging.getLogger(__name__)

#: The fix's stage name, for its measurement and its commit.
FIX_STAGE = "defect_fix_failing_unit_test"
#: Each test that had its one fix, and what came of it.
STORE = ".harness/unit-tests-one-fix.json"
#: Failing unit test files given a fix in one release, at most.
MOST_FILES = 3
#: Characters of the brief, and of what the tests said, the fixer is shown.
MOST_BRIEF_CHARACTERS = 6_000
MOST_FAILURE_CHARACTERS = 6_000

RECORD_KIND = "unit_test_one_fix"
SAID = "A unit test failing on the product as it ships had its one fix"
THE_TEST, THE_PRODUCT, PUT_BACK, NOTHING = "the test was changed", "the product was changed", "put back", "no change"
#: How the release's note of a test changed to agree with the product begins (a note, `completion_verdict`).
CHANGED_AT_RELEASE = "A unit test was changed at release, not the product:"


# --- the decisions (pure) ---------------------------------------------------------------------------------------------


def files_due(failing_by_file: Mapping[str, Iterable[str]], had_one: Iterable[str]) -> list[str]:
    """The failing unit test files with a failing test that has not had its one fix, at most `MOST_FILES`."""
    had = set(had_one)
    return sorted(name for name, tests in failing_by_file.items() if set(tests) - had)[:MOST_FILES]


def not_passing_but_not_failing(targets: Iterable[str], after: Mapping[str, str]) -> list[str]:
    """The failing tests a change removed or skipped: neither a pass nor a failure named is a fix."""
    return sorted(key for key in targets if after.get(key) not in ("passed", "failed"))


def mends_the_product(before: Mapping[str, str], after: Mapping[str, str]) -> bool:
    """Whether a change to the product alone is a fix by the whole unit run: fewer tests fail, every test is still
    reported and none that passed does not now.

    The file the fix was for may still fail: one test can hold a right assertion and a wrong one. Measured: a right
    correction was put back because its own test then stopped at a mistake of the test's, while a test of another file
    passed with it; the product shipped with both faults, and the other test was rewritten to accept one (LF.2619)."""
    failing = [sum(1 for outcome in run.values() if outcome == "failed") for run in (before, after)]
    return (failing[1] < failing[0] and set(before) <= set(after)
            and all(after[key] == "passed" for key, outcome in before.items() if outcome == "passed"))


def the_defect(test_file: str, said: str, *, brief: str, the_product_s: str = "", product: Mapping[str, str] | None = None) -> Any:
    """What the one fixer is asked. `the_product_s`: why the cause is the product's, when it is; `product`: the product
    files the test uses, shown as they are built."""
    from app.agents.specialists import ReportedDefect
    from app.graph.unit_tests_repaired import as_built

    which = (
        f"The cause is the product's: {the_product_s}. Correct the product so these tests pass; the test file is not "
        "yours to change here."
        if the_product_s else
        "Either side may be wrong: the product may not do what the brief and the specification ask, or the test may "
        "ask for what they never said. Decide from the brief and the specification, not from which side is easier to "
        "change. Where the test is right, the product file is the one to correct: name it instead of this file. Where "
        "the test is wrong, correct this file to check what the brief and the specification do say, under the same "
        "test names. The file you change says which side was wrong."
    )
    return ReportedDefect(
        description=(
            f"A unit test in `{test_file}` still fails on the product about to ship, while the locked acceptance suite "
            f"passes. {which} Never remove, skip or weaken a test to make it pass."
            + (f"\n\n--- The brief ---\n{brief[:MOST_BRIEF_CHARACTERS]}" if brief.strip() else "")
            + as_built(product or {})
        ),
        severity="major",
        reproduction_steps=str(said or "")[:MOST_FAILURE_CHARACTERS],
        expected_behavior=f"Every test in `{test_file}` passes, and the product does what the brief asks.",
        actual_behavior=str(said or "")[:1_500] or "the test fails",
        affected_files=[test_file],
        owner="backend" if the_product_s else "testing",
    )


# --- the record -------------------------------------------------------------------------------------------------------


def _read(root: Path) -> dict[str, dict[str, Any]]:
    try:
        found = json.loads((root / STORE).read_text(encoding="utf-8"))
        return {str(k): dict(v) for k, v in found.items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def _remember(root: Path, tests: Iterable[str], test_file: str, outcome: str, changed: Iterable[str],
              why: str = "") -> None:
    """`why`: why a change was put back; kept here, where a log line goes with its process."""
    files = sorted(changed)
    try:
        known = _read(root)
        known.update({key: {"file": test_file, "outcome": outcome, "changed": files, **({"why": why[:400]} if why else {})}
                      for key in tests})
        (root / STORE).parent.mkdir(parents=True, exist_ok=True)
        (root / STORE).write_text(json.dumps(known, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        logger.warning("Could not record the one fix of %s", test_file)
    message = f"{SAID}: `{test_file}`, {outcome}" + (f" ({', '.join(files)})" if files else "") + (f": {why[:400]}" if why else "")
    logger.warning(message)
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), "release", RECORD_KIND, message=message, file=test_file, outcome=outcome)
    except Exception:  # noqa: BLE001 - the release goes on unrecorded
        logger.debug("Could not record a unit test's one fix", exc_info=True)


def at_release(root: str | Path) -> list[str]:
    """The release's notes of the unit tests changed to agree with the product, one a file; [] when none."""
    by_file: dict[str, list[str]] = {}
    for key, entry in _read(Path(root)).items():
        if entry.get("outcome") == THE_TEST:
            by_file.setdefault(str(entry.get("file") or ""), []).append(key)
    return [f"{CHANGED_AT_RELEASE} `{name}` failed on the product and was corrected as out of step with the brief: "
            + "; ".join(sorted(tests)[:6]) + (f" and {len(tests) - 6} more" if len(tests) > 6 else "") + "."
            for name, tests in sorted(by_file.items())]


# --- the shell --------------------------------------------------------------------------------------------------------


def _move(root: Path, pairs: Iterable[tuple[str, str]]) -> None:
    for source, target in pairs:
        if (root / source).is_file() and not (root / target).exists():
            (root / target).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(root / source), str(root / target))


def _moved_out(root: Path, had_one: Iterable[str]) -> dict[str, str]:
    """{test file: where it was moved} of each set-aside file with a test that has not had its one fix. One that did
    not compile stays out: with it back, no unit test runs."""
    from app.graph import unit_test_quarantine as quarantine

    had = set(had_one)
    return {str(entry["file"]): str(entry["moved_to"]) for key, entry in quarantine.set_aside(root).items()
            if entry.get("file") and entry.get("moved_to") and entry.get("kind") != quarantine.DID_NOT_COMPILE
            and key not in had and (root / str(entry["moved_to"])).is_file()
            and not (root / str(entry["file"])).exists()}


def _failing_by_file(root: Path, project: str, outcomes: Mapping[str, str]) -> dict[str, list[str]]:
    from app.graph.unit_test_quarantine import finder
    from app.stacks import unit_test_home

    file_of, found = finder(root, project), {}
    for key in sorted(k for k, outcome in outcomes.items() if outcome == "failed"):
        path = file_of(key)
        name = path.resolve().relative_to(root.resolve()).as_posix() if path is not None and path.is_file() else ""
        if name and unit_test_home.is_a_unit_test_file(root, name):
            found.setdefault(name, []).append(key)
    return found


def _why_the_product_s(root: Path, tests: list[str], messages: Mapping[str, str]) -> tuple[str, list[str]]:
    """(why the cause is the product's, the product files it names); ("", []) when either side may be wrong."""
    from app.acceptance.concurrent_write_probe import shows_writes_at_once_failing
    from app.analysis import unit_failure_side
    from app.graph import unit_test_against_the_brief

    for key in tests:
        located = unit_failure_side.the_product_s(messages.get(key, ""), root)
        if located:
            return f"the error is raised in {', '.join(f'`{f}`' for f in located[:3])}", located
    for key in tests:
        if shows_writes_at_once_failing(key, messages.get(key, "")):
            return "the test makes writes at the same moment, which the acceptance suite does not", []
    for quote in unit_test_against_the_brief.supported(root, tests, messages).values():
        return f'the brief supports the test: "{quote}"', []
    return "", []


def _one_fix(root: Path, name: str, project: str, model: Any, state: Any) -> None:
    """One fixer on one failing unit test file, measured, kept or put back, and recorded."""
    from app import ci
    from app.graph import engineering, specification_consistency
    from app.graph.rewritten_fixes import fix_by_rewriting
    from app.graph.unfinished_build import product_sources
    from app.graph.unit_test_quarantine import finder
    from app.graph.unit_tests_repaired import Trial, _changed, _the_product_it_uses, _the_product_s_bytes, \
        _the_report, keeps

    base = engineering.before_a_fix(str(root), FIX_STAGE)
    read = _the_report(root)
    if not base or read is None:
        return  # nothing to go back to, or nothing measured: no fix without its guard
    before, messages = read
    tests = _failing_by_file(root, project, before).get(name) or []
    if not tests:
        return
    said = "\n\n".join(f"{key}:\n{messages.get(key, '')}".strip() for key in tests)
    why, located = _why_the_product_s(root, tests, messages)
    sources = set(product_sources(root))
    used = _the_product_it_uses(root, name, said)
    if why:
        files = [f for f in located if f in sources][:2] or list(used)[:2]
    else:
        files = [name]

    def may_write(path: str) -> bool:
        return path in sources or (not why and path == name)

    def in_the_file(outcomes: Mapping[str, str]) -> set[str]:
        look, target = finder(root, project), (root / name).resolve()
        return {key for key in outcomes if look(key) == target}

    product, test_before, held = _the_product_s_bytes(root), (root / name).read_bytes(), in_the_file(before)
    fix_by_rewriting(the_defect(name, said, brief=specification_consistency.the_brief(state), the_product_s=why,
                                product=used),
                     root, model, specification=state.get("technical_specification"),
                     stack=getattr(state.get("stack_selection"), "technology_stack", None),
                     may_write=may_write, files=files or None)
    changed = _changed(product, _the_product_s_bytes(root))
    test_changed = not (root / name).is_file() or (root / name).read_bytes() != test_before
    if not changed and not test_changed:
        _remember(root, tests, name, NOTHING, [])
        return
    wrote = [*changed, *([name] if test_changed else [])]
    broken = engineering.after_a_fix(str(root), base, FIX_STAGE, f"the failing unit tests of {name}")
    if broken:
        _remember(root, tests, name, PUT_BACK, wrote, str(broken))
        return
    latest, head = ci.load(root, "latest"), ci.commit(root, f"After {FIX_STAGE}")
    now = _the_report(root)
    after = now[0] if now is not None else None
    kept, reason = keeps(Trial(before=before, after=after, in_the_file_before=held,
                               in_the_file_after=in_the_file(after) if after is not None else set()))
    if not kept and not test_changed and after is not None and mends_the_product(before, after):
        kept = True
    if latest is None or not head or latest.commit != head:
        kept, reason = False, "it could not be measured"
    elif after is not None and (gone := not_passing_but_not_failing(tests, after)):
        kept, reason = False, f"{len(gone)} failing test(s) were removed or skipped"
    if kept:
        # Its tests that still fail had their one fix too; the change stays for those it made pass.
        _remember(root, tests, name, THE_TEST if test_changed else THE_PRODUCT, wrote)
        return
    logger.warning("Put back the one fix of %s: %s", name, reason)
    if not ci.revert_to(root, base):
        logger.error("Could not put back the one fix of %s", name)
    _remember(root, tests, name, PUT_BACK, wrote, reason)


def each_once(state: Any, ctx: Any, root: str | Path, failing: list[str], measure: Callable[[], list[str]]) -> list[str]:
    """The unit tests failing once each failing unit test file had its one fix; `failing` when none was due.

    The caller has checked that the locked suite and the production build are green; `failing` is its unit run, whose
    report is on disk, and `measure` runs the unit tests again. Never raises past a stopped run."""
    from app import ci
    from app.graph import unit_test_quarantine as quarantine
    from app.stacks import contract

    base = Path(root)
    out: dict[str, str] = {}
    try:
        if any(name in ci.UNIT_RUNS_WITHOUT_A_REPORT for name in failing):
            return failing
        had = _read(base)
        out = _moved_out(base, had)
        if not out and not set(failing) - set(had):
            return failing
        from app.graph.unit_tests_repaired import _the_report

        project = str((contract.read(base) or {}).get("project") or "")
        if not project:
            return failing
        if out:
            _move(base, ((moved, name) for name, moved in out.items()))
            measure()
        read = _the_report(base)
        due = files_due(_failing_by_file(base, project, read[0]), had) if read is not None else []
        if due:
            from app.graph import specification_consistency, unit_test_against_the_brief
            from app.graph.context import a_model_to_call
            from app.graph.escalation import _the_fixer_s_model

            model = _the_fixer_s_model(state, ctx)
            if model is not None:
                with unit_test_against_the_brief.judged_by(
                        specification_consistency.the_brief(state),
                        unit_test_against_the_brief.ask_with(lambda: a_model_to_call(ctx))):
                    for name in due:
                        _one_fix(base, name, project, model, state)
        if not due and not out:
            return failing
        left = measure()
        if out:
            # A file brought back none of whose tests pass goes out again, as it was: it is still set aside.
            read = _the_report(base)
            look = quarantine.finder(base, project)
            passing = {look(key) for key, outcome in (read[0] if read is not None else {}).items() if outcome == "passed"}
            still_out = {name: moved for name, moved in out.items() if (base / name).resolve() not in passing}
            if still_out:
                _move(base, still_out.items())
                left = measure()
        return left
    except Exception as error:  # noqa: BLE001 - the release judges the tests as it did before
        from app.models.call_gate import raise_if_the_run_stopped

        _move(base, out.items())
        raise_if_the_run_stopped(error)
        degraded("release.unit_test_one_fix", error)
        return failing


def effects_lines(records: Iterable[Any]) -> list[str]:
    """`loop.sh effects` (LF.2588): the one fixes at release, and which side each changed."""
    rows = [r for r in records or () if isinstance(r, dict) and r.get("kind") == RECORD_KIND]
    head = "LF.2588 failing unit tests given one fix at release"
    if not rows:
        return [f"     -  {head}: not reached"]
    count = {outcome: sum(1 for r in rows if r.get("outcome") == outcome)
             for outcome in (THE_PRODUCT, THE_TEST, PUT_BACK, NOTHING)}
    return [f"  {len(rows):>4}  {head} (" + ", ".join(f"{n} {outcome}" for outcome, n in count.items()) + ")"]


__all__ = ["CHANGED_AT_RELEASE", "FIX_STAGE", "MOST_FILES", "RECORD_KIND", "STORE", "at_release", "each_once",
           "effects_lines", "files_due", "not_passing_but_not_failing", "the_defect"]
