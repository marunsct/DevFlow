"""The product's unit tests are run when they are written, and again after each rewrite of the product while it is
built (combined plan 2026-12-22, item 4; LF.2349, behind `UNIT_TESTS_RUN_WHEN_WRITTEN`, off until measured).

Measured over 7 days: 24 of 294 runs ended "exhausted remediation attempts; every acceptance test due passes and only
the unit tests fail", and a unit test shortfall marked 21% of runs. The product's unit tests were drafted, or written by
the testing work order, and first run in a remediation round, after the product had moved away from them; about 8 of
27 such runs opened with a test file that did not even build or load. LF.2338 repairs such a file beside a green
suite; this asks its writer while the writer is still at work.

With the switch on, when every builder of a plan has handed over and nothing else sends one back
(`nodes.building._on_to_the_ci_gate`), the project's unit command runs (the pack's, as the test round runs it, so an
unchanged product's run stands for the test round too: MEASURE_ONCE). Each unit test file this plan wrote is read from
the runner's report, or from the compiler when the run wrote none:

- a file that does not build or load goes back to the work order that wrote it, once, with what the compiler or the
  collector said;
- a test that fails against the product as just built goes back to its writer with its message, to decide whether
  the test or the product is wrong;
- a failure raised in the product's own code before any assertion (`unit_failure_side.the_product_s`) goes to the
  builder of that product file instead, product code allowed.

Each file is sent back once a plan attempt (`builders_sent_back`); a product state is checked once. After the
builders sent back rewrite, the next hand-over runs the unit tests again, and a test that passed at the last check and
fails now is drift. One transcript record per check (`RECORD_KIND`, its message beginning `SAID`) holds what
`loop.sh effects` (LF.2349) totals per run: files checked at writing, failed to load, sent back, fixed at writing, and
drift after rewrites. Nothing here names a language, a framework or a runner: the command is the pack's, the
compiler is the project's (`compiler_check`), and a report's wording is read by the patterns LF.2337 reads a test file
that does not build by.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "UNIT_TESTS_RUN_WHEN_WRITTEN"
#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("When the builders of a plan hand over, the product's unit tests are run at once: a test file that "
               "does not build or load goes back to the work order that wrote it, a failing test to its writer (or to "
               "the builder of the product file its error is raised in), once each; tests that passed and fail after "
               "a later rewrite are counted as drift.")

#: How each record of a check begins; the switch-firing check reads it.
SAID = "The product's unit tests were run when written"
#: The transcript record of each check.
RECORD_KIND = "unit_tests_at_writing"
#: The last check's outcomes, product state and files sent back, kept between hand-overs.
STORE = ".harness/unit-tests-at-writing.json"
#: The `builders_sent_back` entry of a file sent back, followed by its path: once a plan attempt.
SENT_MARK = "unit tests at writing:"

#: Files sent back at one hand-over, at most.
MOST_FILES = 6
#: Characters of what one file (or one failing test) said that its writer is shown.
MOST_SAID = 1_500
#: Failing tests of one file shown to its writer.
MOST_TESTS_SHOWN = 5

DID_NOT_LOAD = "did not load"
FAILS = "fails"
PRODUCT = "product"

LOAD_HEADING = "Your unit test files do not build or load"
LOAD_OPENING = ("The harness ran the project's unit tests as soon as this work order's test files were written. These "
                "files do not build or load, so none of their tests run:")
LOAD_CLOSING = ("Correct each file so that it builds and loads against the product as it is built now: every name, "
                "signature, import and setup it uses must be the product's own. Keep every test it holds and what "
                "each one checks. Then check it as your work order says.")
FAIL_HEADING = "Your unit tests fail against the product as it is built"
FAIL_OPENING = ("The harness ran the project's unit tests as soon as this work order's test files were written. These "
                "tests fail against the product as it is built now:")
FAIL_CLOSING = ("Decide for each whose side it is on. Where the test reaches the product by a name, an argument or a "
                "setup the product does not have, correct the test and keep what it checks. Where the test is right "
                "by the specification and the product is wrong, leave the test as it is and say in your report which "
                "product file must change and how.")
PRODUCT_HEADING = "A unit test fails in your file's code"
PRODUCT_OPENING = ("The harness ran the project's unit tests as soon as they were written. These fail with an error "
                   "raised in your files' code, before any check is reached:")
PRODUCT_CLOSING = ("Correct your file where the error is raised, as your work order asks, and check it as your work "
                   "order says. Where the test calls your code in a way your work order does not promise, say so in "
                   "your report and leave the code as it is.")

_PASSED = "passed"
_FAILED = "failed"


def enabled() -> bool:
    """Whether the product's unit tests are run when they are written and after each rewrite of the product."""
    return is_on(NAME, ON_BY_DEFAULT)


# --- reading one unit run (pure but for the files on disk) ------------------------------------------------------------


def does_not_load(message: str) -> bool:
    """Whether a failing test's words say its file did not build or load: a compiler's error, a test module the runner
    could not import or collect. An assertion that was reached never reads so."""
    from app.analysis.unit_failure_side import assertion_reached
    from app.graph.rewritten_fixes import _DOES_NOT_BUILD

    text = str(message or "")
    if not text.strip() or assertion_reached(text):
        return False
    return bool(_DOES_NOT_BUILD.search(text)) or "collection failure" in text.lower()


@dataclass
class Reading:
    """What one unit run says of each unit test file, by its workspace-relative path."""

    #: Each test's outcome by the runner's key ({} when the run wrote no report).
    outcomes: dict[str, str] = field(default_factory=dict)
    #: Test files that do not build or load, and what the compiler or the collector said.
    did_not_load: dict[str, str] = field(default_factory=dict)
    #: Test files that loaded with failing tests: [(the test's key, what it said)].
    failing: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    #: Product files a failing test's error is raised in: [(the test file, the test's key, what it said)].
    product_side: dict[str, list[tuple[str, str, str]]] = field(default_factory=dict)
    #: Product files the compiler reports errors in (no test file is at fault; not sent back from here).
    product_does_not_build: list[str] = field(default_factory=list)


def _relative(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _the_file_of(root: Path, project: str, key: str, message: str, finder: Callable[[str], Path | None],
                 files: Sequence[str]) -> str:
    """The unit test file a failing test's key (or, for a file the runner could not collect, its message) names; ""."""
    from app.graph.unit_test_quarantine import the_file_a_name_points_to

    found = finder(key)
    if found is not None and found.is_file():
        return _relative(root, found)
    named = the_file_a_name_points_to(key, list(files))
    if named:
        return named
    # A file the runner could not collect is reported under its module's name, its path only in the message.
    text = str(message or "")
    prefix = f"{project.strip('/')}/" if project else ""
    mentioned = [path for path in files
                 if path in text or (prefix and path.startswith(prefix) and path[len(prefix):] in text)]
    return mentioned[0] if len(mentioned) == 1 else ""


def read_the_report(root: str | Path, project: str, outcomes: Mapping[str, str],
                    messages: Mapping[str, str]) -> Reading:
    """Each failing test of a unit run's report sorted by its file and by whose side it is on."""
    from app.analysis import unit_failure_side
    from app.graph.unit_test_quarantine import finder
    from app.stacks import unit_test_home

    base = Path(root)
    reading = Reading(outcomes=dict(outcomes))
    look = finder(base, project)
    files = unit_test_home.unit_test_files(base)
    for key in sorted(k for k, outcome in outcomes.items() if outcome == _FAILED):
        message = str(messages.get(key) or "")
        name = _the_file_of(base, project, key, message, look, files)
        located = unit_failure_side.the_product_s(message, base)
        if located:
            for product in located:
                reading.product_side.setdefault(product, []).append((name, key, message))
            continue
        if not name or not unit_test_home.is_a_unit_test_file(base, name):
            continue
        if does_not_load(message):
            said = reading.did_not_load.get(name, "")
            reading.did_not_load[name] = (said + "\n" + message).strip() if message not in said else said
            reading.failing.pop(name, None)
        elif name not in reading.did_not_load:
            reading.failing.setdefault(name, []).append((key, message))
    return reading


def read_the_compiler(root: str | Path, errors: Iterable[Mapping[str, Any]]) -> Reading:
    """A unit run that wrote no report, read from the compiler's errors: those in unit test files make them files that
    do not build; those in product files are the product's."""
    from app.stacks import unit_test_home

    base = Path(root)
    reading = Reading()
    for error in errors or ():
        name = str(error.get("file") or "").strip("/")
        if not name or not (base / name).is_file():
            continue
        line = f"`{name}` line {error.get('line')}: {error.get('message')}"
        if unit_test_home.is_a_unit_test_file(base, name):
            reading.did_not_load[name] = (reading.did_not_load.get(name, "") + "\n" + line).strip()
        elif name not in reading.product_does_not_build:
            reading.product_does_not_build.append(name)
    return reading


def drifted(before: Mapping[str, str], now: Mapping[str, str]) -> list[str]:
    """The tests that passed at the last check and fail now. A test the run did not reach is not counted. Pure."""
    return sorted(key for key, outcome in before.items() if outcome == _PASSED and now.get(key) == _FAILED)


def is_one_of(path: str, written: Iterable[str]) -> bool:
    """Whether workspace-relative `path` is one of the files `written` names (written from the workspace or from the
    project's folder)."""
    for other in written:
        other = str(other or "").strip().lstrip("./").strip("/")
        if other and (path == other or path.endswith("/" + other)):
            return True
    return False


def _bounded(text: str) -> str:
    text = str(text or "").strip()
    return text if len(text) <= MOST_SAID else text[:MOST_SAID - 15].rstrip() + "\n... (cut)"


@dataclass
class SendBacks:
    """The notes for the work orders to send back, and the files each sends back."""

    notes: dict[str, str] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)  # path -> why (DID_NOT_LOAD, FAILS, PRODUCT)


def send_backs(reading: Reading, written: Sequence[str], owner: Callable[[str], str | None],
               already: Iterable[str] = ()) -> SendBacks:
    """Who is sent what: each unit test file this plan wrote that does not load, or whose tests fail, to its writer;
    each product file a failing test's error is raised in, to its builder. A file already sent back this plan attempt
    is not sent again, and at most `MOST_FILES` are sent at once. Pure given `owner`."""
    sent = {str(path) for path in already}
    lines: dict[str, dict[str, list[str]]] = {}
    out = SendBacks()

    def add(stage: str | None, kind: str, path: str, line: str) -> bool:
        if not stage or path in sent or len(out.files) >= MOST_FILES:
            return False
        lines.setdefault(stage, {}).setdefault(kind, []).append(line)
        out.files[path] = kind
        return True

    for path, said in sorted(reading.did_not_load.items()):
        if is_one_of(path, written):
            add(owner(path), DID_NOT_LOAD, path, f"`{path}`:\n{_bounded(said)}")
    for path, failing in sorted(reading.failing.items()):
        if is_one_of(path, written):
            shown = "\n".join(f"  {key}: {_bounded(message)}" for key, message in failing[:MOST_TESTS_SHOWN])
            more = f"\n  ... and {len(failing) - MOST_TESTS_SHOWN} more" if len(failing) > MOST_TESTS_SHOWN else ""
            add(owner(path), FAILS, path, f"`{path}`, {len(failing)} failing:\n{shown}{more}")
    for product, failing in sorted(reading.product_side.items()):
        if not any(is_one_of(test, written) for test, _, _ in failing):
            continue
        shown = "\n".join(f"  {key} (in `{test}`): {_bounded(message)}" for test, key, message in
                          failing[:MOST_TESTS_SHOWN])
        add(owner(product), PRODUCT, product, f"`{product}`:\n{shown}")
    heads = {DID_NOT_LOAD: (LOAD_HEADING, LOAD_OPENING, LOAD_CLOSING),
             FAILS: (FAIL_HEADING, FAIL_OPENING, FAIL_CLOSING),
             PRODUCT: (PRODUCT_HEADING, PRODUCT_OPENING, PRODUCT_CLOSING)}
    for stage, by_kind in lines.items():
        out.notes[stage] = "".join(
            f"\n\n--- {heads[kind][0]} ---\n{heads[kind][1]}\n" + "\n".join(f"- {line}" for line in said)
            + f"\n{heads[kind][2]}"
            for kind, said in by_kind.items())
    return out


# --- the shell --------------------------------------------------------------------------------------------------------


def _read_store(root: Path) -> dict[str, Any]:
    try:
        found = json.loads((root / STORE).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_store(root: Path, record: Mapping[str, Any]) -> None:
    try:
        (root / STORE).parent.mkdir(parents=True, exist_ok=True)
        (root / STORE).write_text(json.dumps(dict(record)) + "\n", encoding="utf-8")
    except OSError:
        logger.debug("Could not keep the unit tests' check at writing", exc_info=True)


def _the_unit_run(root: str) -> tuple[bool | None, str]:
    from app.graph.workflow import _run_unit_tests_procedurally

    return _run_unit_tests_procedurally(root)


def _the_reading(root: Path, project: str, passed: bool | None, output: str,
                 compile_errors: Callable[[], list[dict]] | None) -> Reading:
    from app import ci

    report = ci.unit_outcomes_in_the_pack_s_report(root)
    if report is not None and report[1]:
        return read_the_report(root, project, report[0], ci.unit_failure_messages_in_the_pack_s_report(root))
    if passed is not False:
        return Reading()
    from app.graph.workflow import _the_failing_unit_tests

    if _the_failing_unit_tests(str(root)) != [ci.UNIT_TESTS_DID_NOT_RUN]:
        return Reading()  # held to its time limit, or collected nothing: no test file's fault
    if compile_errors is None:
        from app.analysis import compiler_check

        errors = compiler_check.findings(root, project)
    else:
        errors = compile_errors()
    reading = read_the_compiler(root, errors)
    if not reading.did_not_load and not reading.product_does_not_build:
        # No compiler to ask, or it said nothing: the runner's own words, when they say the tests did not build.
        from app.stacks import unit_test_home

        named = [path for path in unit_test_home.unit_test_files(root) if path in output
                 or (project and path.startswith(project.strip("/") + "/")
                     and path[len(project.strip("/")) + 1:] in output)]
        if does_not_load(output) and len(named) == 1:
            reading.did_not_load[named[0]] = _bounded(output[-MOST_SAID * 2:])
    return reading


def _written_this_plan(state: Any, root: Path) -> list[str]:
    """The unit test files this plan's work orders wrote, workspace-relative."""
    from app.stacks import unit_test_home

    named: list[str] = []
    for output in (state.get("specialist_outputs") or {}).values():
        for path in [*(getattr(output, "changed_files", None) or []), *(getattr(output, "tests", None) or [])]:
            if str(path).strip() and str(path) not in named:
                named.append(str(path))
    return [path for path in unit_test_home.unit_test_files(root) if is_one_of(path, named)]


def _note(stage: str, **fields: Any) -> None:
    """One transcript record of a check. Never raises."""
    try:
        from app.observability.transcript import _run_id_from_config, record

        summary = ", ".join(f"{key.replace('_', ' ')} {value}" for key, value in fields.items()
                            if isinstance(value, int))
        record(_run_id_from_config(), stage, RECORD_KIND, message=f"{SAID}: {summary}", **fields)
    except Exception:  # noqa: BLE001 - the build goes on unrecorded
        logger.debug("Could not record the unit tests' check at writing", exc_info=True)


def checked(state: Any, *, measure: Callable[[str], tuple[bool | None, str]] | None = None,
            compile_errors: Callable[[], list[dict]] | None = None, stage: str = "specialist_dispatch",
            ) -> dict[str, Any] | None:
    """The update that sends the writers of failing unit test files back, once a plan attempt; None to go on.

    Runs the project's unit tests (`measure`, the test round's unit run by default) when the product changed since the
    last check, records the check, and returns `unfinished_orders` and `builders_sent_back` for what goes back. Off,
    or when it cannot say: None. Never raises."""
    if not enabled():
        return None
    try:
        root = Path(str(getattr(state.get("repository"), "root_path", "") or ""))
        tasks = list(getattr(state.get("milestone_plan"), "delegated_tasks", None) or [])
        if not str(root) or not root.is_dir() or not tasks:
            return None
        from app.acceptance.unstable import fingerprint
        from app.stacks import contract

        state_now = fingerprint(root)
        store = _read_store(root)
        if state_now and store.get("fingerprint") == state_now:
            return None  # this product was checked as it is
        record = contract.read(root)
        if record is None:
            return None
        project = str(record.get("project") or "")
        from app.stacks import unit_test_home

        if not unit_test_home.unit_test_files(root):
            return None  # no unit test written yet: nothing to run
        passed, output = (measure or _the_unit_run)(str(root))
        if passed is None:
            _write_store(root, {**store, "fingerprint": state_now})
            return None
        reading = _the_reading(root, project, passed, str(output or ""), compile_errors)
        written = _written_this_plan(state, root)
        drift = drifted(store.get("last") or {}, reading.outcomes) if store.get("last") else []
        earlier_sent = dict(store.get("sent") or {})
        still = {*reading.did_not_load, *reading.failing, *reading.product_side, *reading.product_does_not_build}
        # Only a run that said something of the files: one held to its time limit says nothing was fixed.
        measured = passed is True or bool(reading.outcomes or reading.did_not_load or reading.product_does_not_build)
        fixed = sorted(path for path in earlier_sent
                       if measured and path not in still and path not in (store.get("fixed") or []))

        from app.graph.workflow import _specialist_stage_name
        from app.tools.testing_blockers import owner_of

        stages = {_specialist_stage_name(task, index): task for index, task in enumerate(tasks)}
        marks = list(state.get("builders_sent_back") or [])
        already = [mark[len(SENT_MARK):].strip() for mark in marks if str(mark).startswith(SENT_MARK)]
        decided = send_backs(reading, written,
                             lambda path: owner_of(path, stages, refused_to="", root=root), already)
        _write_store(root, {
            "fingerprint": state_now,
            "last": reading.outcomes or store.get("last") or {},
            "sent": {**earlier_sent, **decided.files},
            "fixed": sorted({*(store.get("fixed") or []), *fixed}),
        })
        _note(stage, checked=len(written), did_not_load=sum(1 for p in reading.did_not_load if is_one_of(p, written)),
              failing_files=sum(1 for p in reading.failing if is_one_of(p, written)),
              sent_back=len(decided.files), fixed=len(fixed), drift=len(drift),
              files=sorted(decided.files), drifted=drift[:20], fixed_files=fixed)
        if drift:
            logger.warning("%d unit test(s) that passed at the last check fail after the rewrite: %s", len(drift),
                           "; ".join(drift[:5]))
        if not decided.notes:
            return None
        logger.warning("Unit tests run at writing: back to %s for %s", ", ".join(decided.notes),
                       ", ".join(f"{path} ({why})" for path, why in decided.files.items()))
        return {"unfinished_orders": decided.notes,
                "builders_sent_back": [*marks, *(f"{SENT_MARK} {path}" for path in decided.files)]}
    except Exception as error:  # noqa: BLE001 - the build goes on to CI as before
        from app.models.call_gate import raise_if_the_run_stopped
        from app.observability.degraded import degraded

        raise_if_the_run_stopped(error)
        degraded("unit_tests_at_writing", error)
        return None


def effects_lines(records: Iterable[Any]) -> list[str]:
    """`loop.sh effects` (LF.2349): the unit tests run when written, and what each check found."""
    rows = [r for r in records or () if isinstance(r, dict) and r.get("kind") == RECORD_KIND]
    head = "LF.2349 unit tests run when written"
    if not rows:
        return [f"     -  {head}: not reached"]

    def total(name: str) -> int:
        return sum(int(r.get(name) or 0) for r in rows if str(r.get(name) or "0").isdigit())

    checked_most = max((int(r.get("checked") or 0) for r in rows if str(r.get("checked") or "0").isdigit()),
                       default=0)
    return [f"  {len(rows):>4}  {head} ({checked_most} test file(s) checked at writing; {total('did_not_load')} did "
            f"not load, {total('sent_back')} sent back, {total('fixed')} fixed at writing, {total('drift')} test(s) "
            f"drifted after rewrites)"]


__all__ = ["DID_NOT_LOAD", "FAILS", "MOST_FILES", "NAME", "ON_BY_DEFAULT", "PRODUCT", "RECORD_KIND", "Reading", "SAID",
           "SENT_MARK", "STORE", "SendBacks", "checked", "does_not_load", "drifted", "effects_lines", "enabled",
           "explanation", "is_one_of", "read_the_compiler", "read_the_report", "send_backs"]


declare_switch("UNIT_TESTS_RUN_WHEN_WRITTEN", "Unit test signal", signal=SAID, record=RECORD_KIND,
               review_by="2027-01-31")
