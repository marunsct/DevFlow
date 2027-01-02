"""A failing unit test file beside a green locked suite is repaired on its own before it is raised (LF.2338, behind
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`, off in code, on in compose).

Measured over 7 days: 24 of 294 runs ended "exhausted remediation attempts; every acceptance test due passes and only
the unit tests fail". All 24 passed every hidden test, yet 22 were not delivered (a unit test set aside is a cut,
`completion_verdict.is_a_unit_shortfall`), and their median wall time was about 135 minutes against about 92. The
product's own unit tests are drafted but not run until a fix round, and later rewrites of the code move away from
them: a test file that called the app's factory with an argument the built one does not take (67 failures), a test
naming a type that does not exist, a test file that did not compile. Those are faults of the test file, and each one
spent the sprint's counted fix attempts. The neighbouring mechanisms leave them: the quarantine (`unit_test_quarantine`)
needs a named test failing in two product states, and a compile error names none; the tests-only first fix
(`TESTS_ONLY_WRITES`, `UNIT_TEST_FIX_BY_FAILURE`) is already a counted attempt; `settle_when_green` ends the attempt
and repairs nothing.

With the switch on, when the locked suite passes every criterion that is due and the unit run fails, before the
"unit tests fail" defect is raised (so no attempt is spent): each failing unit test file (at most `MOST_FILES`) gets one
whole-file rewrite (`rewritten_fixes.fix_by_rewriting`) that may write that file only, shown the product files it uses
as they are built and what it failed with (the runner's messages, or the compiler's lines for a file that did not
compile). The unit tests then run again, and the rewrite is kept only when (`keeps`):

- no product file changed;
- every unit test that passed before still passes;
- the file holds no fewer tests than before, counted by the runner's report (a file the runner could not report,
  because it did not compile, must keep at least half its lines: `LEAST_OF_ITS_LINES`);
- the file's failures fell.

Otherwise the file is put back byte for byte. Whatever still fails is raised and counted as before.

A file one of whose failing tests a measured change tied to a locked test (`locked_test_judged_first.link`) is not
rewritten until the dispute has ruled that the brief supports the locked test (LF.2384): measured, a unit test that
held the brief's rule against a wrong locked test was rewritten here to agree. It is raised, and goes to the dispute
before any fixer.

Never used when a failure puts its cause on the product's side (`unit_failure_side.the_product_s`: no assertion
reached, the error raised in a product file), when a failing test shows writes made at once failing
(`concurrent_write_probe.shows_writes_at_once_failing`: the locked suite sends one write at a time, so its passing says
nothing of them), or when the compiler names a product file: those are raised as today, with product code allowed, so
a real product fault is still fixed. One product state is tried once (`STORE`), so a round that comes back to the same
state does not ask again.

The decisions are pure (`files_to_repair`, `keeps`); `before_raising` is the shell the test round calls. Each file
tried leaves a transcript record (`RECORD_KIND`) whose message begins `SAID`, which `loop.sh effects` and the
switch-firing check read. Nothing here names a language, a framework or a runner.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Collection, Iterable, Mapping, Sequence

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE"
#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("Before a failing unit run beside a green locked suite is raised as a defect, each failing unit test "
               "file is rewritten once on its own, shown the product files it uses as built; the rewrite is kept only "
               "when no product file changed, no passing test broke, no test was dropped and its failures fell. No "
               "fix attempt is spent on it.")

#: How each record of a file tried begins; the switch-firing check reads it.
SAID = "A failing unit test file was rewritten on its own beside a green locked suite"
#: The transcript record of each file tried.
RECORD_KIND = "unit_tests_repaired"
KEPT = "kept"
PUT_BACK = "put back"
#: A file left as it is because one of its tests waits for the brief's ruling against a locked test (LF.2384).
HELD = "held for the brief's ruling"
#: The product states already tried, so one state is asked about once.
STORE = ".harness/unit-tests-repaired.json"

#: Failing unit test files rewritten in one product state, at most.
MOST_FILES = 3
#: Characters of the product files shown with one test file, and of one of them.
MOST_PRODUCT_CHARACTERS = 24_000
MOST_ONE_PRODUCT_FILE = 8_000
#: Characters of what a file failed with that its rewrite is shown.
MOST_FAILURE_CHARACTERS = 6_000
#: A file the runner could not report (it did not compile) keeps at least this share of its non-blank lines.
LEAST_OF_ITS_LINES = 0.5

_PASSED = "passed"
_FAILED = "failed"


def enabled() -> bool:
    """Whether a failing unit test file beside a green locked suite is rewritten on its own before it is raised."""
    return is_on(NAME, ON_BY_DEFAULT)


# --- the decisions (pure) ---------------------------------------------------------------------------------------------


def files_to_repair(failing_by_file: Mapping[str, Sequence[str]], *,
                    on_the_product_s_side: str = "") -> tuple[list[str], str]:
    """(the unit test files to rewrite on their own, in order; why none when there are none).

    `failing_by_file`: each failing unit test file and its failing tests (a file that did not compile, with none
    named). `on_the_product_s_side`: why a failure of this run is the product's, or the run's writes made at once, or
    a compiler error in a product file; then nothing is rewritten and the run is raised as before."""
    if on_the_product_s_side:
        return [], on_the_product_s_side
    files = sorted(name for name in failing_by_file if str(name).strip())
    if not files:
        return [], "no failing test names a unit test file of the project"
    return files[:MOST_FILES], ""


def _non_blank_lines(text: str) -> int:
    return sum(1 for line in str(text or "").splitlines() if line.strip())


@dataclass(frozen=True)
class Trial:
    """One rewrite of one unit test file, measured: what the unit run reported before and after it."""

    before: Mapping[str, str]
    #: None when the unit run after it wrote no report.
    after: Mapping[str, str] | None
    #: The tests of the rewritten file, by the runner's keys, in each report.
    in_the_file_before: Collection[str]
    in_the_file_after: Collection[str]
    #: Product files whose bytes differ after the rewrite.
    product_changed: Collection[str] = ()
    #: The file's text before and after, for a file the runner could not report.
    text_before: str = ""
    text_after: str = ""


def keeps(trial: Trial) -> tuple[bool, str]:
    """Whether the rewrite stays, and why not when it does not. Pure.

    It stays only when no product file changed, every unit test that passed before still passes, the file holds no
    fewer tests than before and its failures fell. A file the runner reported nothing of before (it did not compile)
    must now be reported with a test that passes, and keep at least `LEAST_OF_ITS_LINES` of its non-blank lines."""
    if trial.product_changed:
        return False, "a product file changed: " + ", ".join(sorted(trial.product_changed)[:4])
    if trial.after is None:
        return False, "the unit run after it wrote no report"
    broken = sorted(key for key, outcome in trial.before.items()
                    if outcome == _PASSED and trial.after.get(key) != _PASSED)
    if broken:
        return False, f"{len(broken)} unit test(s) that passed before do not pass now: " + "; ".join(broken[:3])
    held_before, held_after = len(set(trial.in_the_file_before)), len(set(trial.in_the_file_after))
    if held_after < held_before:
        return False, f"the file holds {held_after} test(s), {held_before} before"
    failing_after = sum(1 for key in set(trial.in_the_file_after) if trial.after.get(key) == _FAILED)
    if not held_before:
        if not held_after or failing_after >= held_after:
            return False, "the file still reports no test that passes"
        if _non_blank_lines(trial.text_after) < LEAST_OF_ITS_LINES * _non_blank_lines(trial.text_before):
            return False, "the rewrite cut the file to less than half its lines"
        return True, f"the file now runs: {held_after - failing_after} of {held_after} test(s) pass"
    failing_before = sum(1 for key in set(trial.in_the_file_before) if trial.before.get(key) == _FAILED)
    if failing_after >= failing_before:
        return False, f"its failures did not fall ({failing_before} before, {failing_after} now)"
    return True, f"its failures fell from {failing_before} to {failing_after} of {held_after} test(s)"


# --- what the rewrite is told -----------------------------------------------------------------------------------------


def as_built(product: Mapping[str, str]) -> str:
    """The product files a failing test file uses, for its fixer to read; "" when there are none."""
    shown, used = [], 0
    for path, text in product.items():
        part = text if len(text) <= MOST_ONE_PRODUCT_FILE else text[:MOST_ONE_PRODUCT_FILE] + "\n... (cut)"
        if used + len(part) > MOST_PRODUCT_CHARACTERS:
            break
        shown.append(f"`{path}`:\n```\n{part}\n```")
        used += len(part)
    return ("\n\n--- The product files this test file uses, as they are built ---\n" + "\n\n".join(shown)) \
        if shown else ""


def the_defect(test_file: str, failure: str, product: Mapping[str, str], *, failing: int, held: int) -> Any:
    """What one test file's rewrite is asked to put right: the defect `fix_by_rewriting` is given."""
    from app.agents.specialists import ReportedDefect

    built = as_built(product)
    actual = (f"{failing} of {held} test(s) in `{test_file}` fail." if held
              else f"`{test_file}` does not compile, so none of its tests run.")
    return ReportedDefect(
        description=(
            f"The unit test file `{test_file}` fails while the locked acceptance suite passes in full on this product: "
            "the product does what the specification asks, and this file is out of step with the product as it is "
            "built. It may call a function, a constructor or a type by a name or a signature the product does not "
            "have, import what does not exist, or not compile. Correct this file so its tests reach the product as it "
            "is built below: keep every test it holds, under its name, and change how a test reaches the product "
            "(names, arguments, setup, imports), not what it checks, unless the check contradicts the specification. "
            "The product's files are not yours to change here." + built
        ),
        severity="major",
        reproduction_steps=str(failure or "")[-MOST_FAILURE_CHARACTERS:],
        expected_behavior=(f"Every test in `{test_file}` compiles and passes against the product as it is built, and "
                           "the file holds as many tests as before."),
        actual_behavior=actual,
        affected_files=[test_file],
        owner="testing",
    )


# --- the shell --------------------------------------------------------------------------------------------------------


def _read_store(root: Path) -> list[str]:
    try:
        found = json.loads((root / STORE).read_text(encoding="utf-8")).get("tried") or []
        return [str(state) for state in found]
    except (OSError, ValueError, AttributeError):
        return []


def _remember(root: Path, state: str) -> None:
    if not state:
        return
    try:
        tried = [s for s in _read_store(root) if s != state][-49:] + [state]
        (root / STORE).parent.mkdir(parents=True, exist_ok=True)
        (root / STORE).write_text(json.dumps({"tried": tried}) + "\n", encoding="utf-8")
    except OSError:
        logger.debug("Could not record the product state a unit test repair tried", exc_info=True)


def _the_report(root: Path) -> tuple[dict[str, str], dict[str, str]] | None:
    """(each unit test's outcome, what each failing one said) from the pack's report on disk; None without a report."""
    from app import ci

    read = ci.unit_outcomes_in_the_pack_s_report(root)
    if read is None or not read[1]:
        return None
    return dict(read[0]), ci.unit_failure_messages_in_the_pack_s_report(root)


def _the_product_s_bytes(root: Path) -> dict[str, bytes]:
    from app.graph.unfinished_build import product_sources

    found: dict[str, bytes] = {}
    for path in product_sources(root):
        try:
            found[path] = (root / path).read_bytes()
        except OSError:
            continue
    return found


def _changed(before: Mapping[str, bytes], after: Mapping[str, bytes]) -> list[str]:
    return sorted(path for path in {*before, *after} if before.get(path) != after.get(path))


def _put_back(root: Path, originals: Mapping[str, bytes], now: Mapping[str, bytes]) -> None:
    for path, content in originals.items():
        if now.get(path) != content:
            try:
                (root / path).write_bytes(content)
            except OSError:
                logger.warning("Could not put back %s after a unit test file's rewrite", path)


@dataclass
class _Failing:
    """The failing unit test files of one unit run, what each failed with, and why none may be rewritten."""

    by_file: dict[str, list[str]]
    said: dict[str, str]
    on_the_product_s_side: str = ""


def _by_file_from_the_report(root: Path, project: str, outcomes: Mapping[str, str],
                             messages: Mapping[str, str]) -> _Failing:
    from app.acceptance.concurrent_write_probe import shows_writes_at_once_failing
    from app.analysis import unit_failure_side
    from app.graph.unit_test_quarantine import finder
    from app.stacks import unit_test_home

    file_of = finder(root, project)
    by_file: dict[str, list[str]] = {}
    said: dict[str, str] = {}
    for key in sorted(k for k, outcome in outcomes.items() if outcome == _FAILED):
        message = str(messages.get(key) or "")
        if shows_writes_at_once_failing(key, message):
            return _Failing({}, {}, f"the failing test {key} shows writes made at once failing")
        located = unit_failure_side.the_product_s(message, root)
        if located:
            return _Failing({}, {}, f"the failing test {key} is raised in the product's code ({', '.join(located)})")
        path = file_of(key)
        if path is None or not path.is_file():
            continue
        name = path.resolve().relative_to(root.resolve()).as_posix()
        if not unit_test_home.is_a_unit_test_file(root, name):
            continue
        by_file.setdefault(name, []).append(key)
        said[name] = (said.get(name, "") + f"\n{key}:\n{message}").strip()
    return _Failing(by_file, said)


def _by_file_from_the_compiler(root: Path, project: str, compile_errors: Callable[[], list[dict]] | None) -> _Failing:
    from app.stacks import unit_test_home

    if compile_errors is None:
        from app.analysis import compiler_check

        errors = compiler_check.findings(root, project)
    else:
        errors = compile_errors()
    by_file: dict[str, list[str]] = {}
    said: dict[str, str] = {}
    for error in errors:
        name = str(error.get("file") or "").strip("/")
        if not name or not (root / name).is_file():
            continue
        if not unit_test_home.is_a_unit_test_file(root, name):
            return _Failing({}, {}, f"the compiler names a product file: {name}")
        by_file.setdefault(name, [])
        said[name] = (said.get(name, "") + f"\nline {error.get('line')}: {error.get('message')}").strip()
    return _Failing(by_file, said)


def _the_product_it_uses(root: Path, test_file: str, failure: str) -> dict[str, str]:
    """The product files `test_file` imports, as the code graph knows them, and those its failure names; as built."""
    from app.agents.memory_slices import imports_of
    from app.analysis.unit_failure_side import product_files_located
    from app.graph.unfinished_build import product_sources

    code = product_sources(root)
    named = [*sorted(imports_of(root, [test_file]) & set(code)),
             *(path for path in product_files_located(failure, root) if path in code)]
    return {path: code[path] for path in dict.fromkeys(named)}


def _note(stage: str, test_file: str, outcome: str, why: str) -> None:
    """One transcript record of a file tried. Never raises."""
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), stage, RECORD_KIND, message=f"{SAID}: `{test_file}` {outcome}: {why}",
               file=test_file, outcome=outcome)
    except Exception:  # noqa: BLE001 - the round goes on unrecorded
        logger.debug("Could not record a unit test file's rewrite", exc_info=True)


def repaired(root: str | Path, *, model: Any, measure: Callable[[], tuple[bool | None, str]], output: str,
             stage: str = "test_round", specification: Any = None, stack: Any = None,
             compile_errors: Callable[[], list[dict]] | None = None) -> tuple[bool | None, str] | None:
    """The unit run's (passed, output) after the failing unit test files were rewritten on their own, measured by
    `measure` (the project's unit run); None when nothing was tried and the run is as it was.

    The caller has checked that the locked suite passed every criterion that is due and that the unit run, whose
    report is on disk and whose output is `output`, failed. `compile_errors` asks the compiler (the project's compile
    check by default) when that run wrote no report. Never raises past a rewrite: a file whose rewrite raised is put
    back."""
    from app import ci
    from app.acceptance.unstable import fingerprint
    from app.graph.rewritten_fixes import fix_by_rewriting
    from app.stacks import contract
    from app.tools.repository import write_approved_artifact

    base = Path(root)
    state = fingerprint(base)
    if state and state in _read_store(base):
        return None
    _remember(base, state)
    project = str((contract.read(base) or {}).get("project") or "")
    report = _the_report(base)
    if report is None:
        # A run that wrote no report: one that did not compile is the compiler's to name; one held to its time limit,
        # or that collected nothing, is no test file's fault.
        from app.graph.workflow import _the_failing_unit_tests

        if _the_failing_unit_tests(str(base)) != [ci.UNIT_TESTS_DID_NOT_RUN]:
            return None
        before: dict[str, str] = {}
        failing = _by_file_from_the_compiler(base, project, compile_errors)
    else:
        before, messages = report
        failing = _by_file_from_the_report(base, project, before, messages)
    files, why_not = files_to_repair(failing.by_file, on_the_product_s_side=failing.on_the_product_s_side)
    # A unit test a measured change tied to a locked test is not rewritten to agree until the dispute has ruled that
    # the brief supports the locked test (LF.2384): it may hold the brief's rule against a wrong locked test.
    from app.graph import locked_test_judged_first, unit_test_against_the_brief

    for name in list(files):
        held = locked_test_judged_first.held_for_a_ruling(base, failing.by_file.get(name) or [])
        if not held and (right := unit_test_against_the_brief.supported(base, failing.by_file.get(name) or [])):
            held = "the brief supports " + ", ".join(f"`{key}`" for key in right)
        if held:
            logger.warning("The unit test file %s is not rewritten beside the green suite: %s", name, held)
            _note(stage, name, HELD, held)
            files.remove(name)
            why_not = held
    if not files:
        logger.info("No unit test file is rewritten on its own beside the green suite: %s", why_not)
        return None
    def in_the_file(outcomes: Mapping[str, str], name: str) -> set[str]:
        from app.graph.unit_test_quarantine import finder

        look = finder(base, project)
        target = (base / name).resolve()
        return {key for key in outcomes if look(key) == target}

    result: tuple[bool | None, str] = (False, output)
    in_sync = True
    for name in files:
        failure = failing.said.get(name, "") or output
        held_before = in_the_file(before, name)
        defect = the_defect(name, failure, _the_product_it_uses(base, name, failure),
                            failing=len(failing.by_file.get(name) or []), held=len(held_before))
        original = (base / name).read_bytes()
        product = _the_product_s_bytes(base)

        def write(where: str, path: str, content: str, _name: str = name) -> Any:
            if Path(path).as_posix().removeprefix("./") != _name:
                raise PermissionError(f"only `{_name}` may be written by its rewrite")
            return write_approved_artifact(where, path, content)

        try:
            fix_by_rewriting(defect, base, model, may_name_another=False, specification=specification, stack=stack,
                             may_write=lambda path, _name=name: path == _name, write=write, files=[name])
        except Exception as error:  # noqa: BLE001 - the file goes back below
            from app.models.call_gate import raise_if_the_run_stopped

            (base / name).write_bytes(original)
            _put_back(base, product, _the_product_s_bytes(base))
            raise_if_the_run_stopped(error)
            degraded("unit_tests_repaired.rewrite", error)
            continue
        now = (base / name).read_bytes() if (base / name).is_file() else b""
        if now == original:
            _note(stage, name, PUT_BACK, "the rewrite wrote nothing")
            continue
        passed, said = measure()
        after = _the_report(base)
        after_outcomes = after[0] if after is not None else None
        product_now = _the_product_s_bytes(base)
        trial = Trial(
            before=before, after=after_outcomes,
            in_the_file_before=held_before,
            in_the_file_after=in_the_file(after_outcomes, name) if after_outcomes is not None else set(),
            product_changed=_changed(product, product_now),
            text_before=original.decode("utf-8", errors="replace"), text_after=now.decode("utf-8", errors="replace"),
        )
        kept, why = keeps(trial)
        if kept:
            logger.warning("Kept the rewrite of the unit test file %s beside a green suite: %s", name, why)
            _note(stage, name, KEPT, why)
            result, in_sync = (passed, said), True
            before = dict(after_outcomes or {})
            if passed is True:
                break
            continue
        logger.warning("Put back the rewrite of the unit test file %s beside a green suite: %s", name, why)
        _note(stage, name, PUT_BACK, why)
        (base / name).write_bytes(original)
        _put_back(base, product, product_now)
        in_sync = False
    if not in_sync:
        # The report on disk is of a rewrite put back: measured again, so what is raised is of the product as it is.
        result = measure()
    _remember(base, fingerprint(base))
    return result


def before_raising(state: Any, model: Any, unit_ok: bool | None, unit_output: str, *,
                   measure: Callable[[], tuple[bool | None, str]], stage: str) -> tuple[bool | None, str]:
    """The test round's unit run (passed, output), after the failing unit test files were rewritten on their own when
    the switch is on; as it was otherwise. The caller has checked that the locked suite is green beside it. Never
    raises."""
    if unit_ok is not False or not enabled():
        return unit_ok, unit_output
    try:
        done = repaired(
            state["repository"].root_path, model=model, measure=measure, output=unit_output, stage=stage,
            specification=state.get("technical_specification"),
            stack=getattr(state.get("stack_selection"), "technology_stack", None),
        )
    except Exception as error:  # noqa: BLE001 - raised as before
        from app.models.call_gate import raise_if_the_run_stopped

        raise_if_the_run_stopped(error)
        degraded("unit_tests_repaired", error)
        return unit_ok, unit_output
    return done if done is not None else (unit_ok, unit_output)


def effects_lines(records: Iterable[Any]) -> list[str]:
    """`loop.sh effects` (LF.2338): unit test files rewritten on their own beside a green suite, kept and put back."""
    rows = [r for r in records or () if isinstance(r, dict) and r.get("kind") == RECORD_KIND]
    head = "LF.2338 failing unit test files rewritten on their own beside a green suite"
    if not rows:
        return [f"     -  {head}: not reached"]
    kept = sum(1 for r in rows if r.get("outcome") == KEPT)
    held = sum(1 for r in rows if r.get("outcome") == HELD)
    return [f"  {len(rows):>4}  {head} ({kept} kept, {len(rows) - kept - held} put back"
            + (f", {held} held for the brief's ruling" if held else "") + ")"]


__all__ = ["HELD", "KEPT", "LEAST_OF_ITS_LINES", "MOST_FILES", "NAME", "ON_BY_DEFAULT", "PUT_BACK", "RECORD_KIND", "SAID",
           "STORE", "Trial", "as_built", "before_raising", "effects_lines", "enabled", "explanation", "files_to_repair", "keeps",
           "repaired", "the_defect"]


declare_switch("UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE", "Unit test signal", signal=SAID, record=RECORD_KIND,
               on="measured over 156 runs, half with it: no time lost, and no run with it lost a hidden test (2027-01-02)",
               review_by="2027-01-31")
