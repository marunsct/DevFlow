"""The acceptance suite: where it lives, locking it, running it, reading it.

The suite is written by the QA stage from the numbered criteria, reviewed, and
then locked: its files are copied to `.harness/acceptance-snapshot/` with their
checksums, every write tool refuses to change them, and anything that changes
them anyway (a shell command, say) is put back before each run. Only the QA
stage, reopened through a recorded change, may change it again.

The harness runs it - the pack's command, or the command a QA stage declared
for a stack no pack covers - and reads the JUnit report, so "which criteria
pass" is decided by the runner's record and never by a model's summary of it.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from app.acceptance import junit, suite_parts
from app.acceptance.failure_said import what_it_said
from app.acceptance.criteria import Criterion, from_records
from app.stacks import contract, test_runners
from app.analysis.walk import files_under
from app.stacks.languages import NOT_THE_PRODUCT, helper_readings_by_suffix
from app.switches import BUILT, declare_switch

logger = logging.getLogger(__name__)

STATE_FILE = f"{contract.HARNESS_DIR}/acceptance.json"
SNAPSHOT_DIR = f"{contract.HARNESS_DIR}/acceptance-snapshot"
#: The suite as it ran before an at-the-limit send-back, kept so a send-back can never cost the run its suite.
BEFORE_THE_SEND_BACK = f"{contract.HARNESS_DIR}/suite-before-the-send-back.json"
#: The review's once-per-lock send-backs at its limit, in the suite's state; every lock clears them with the copy
#: above, so a reopened suite has them again. Found in a code review: a repair out of rounds locked without clearing
#: them, so the next reopen had none and could later put back a suite from before that lock.
ONCE_AT_THE_LIMIT = ("partial_strengthened_once", "cannot_pass_repaired_once", "strengthened_once", "cannot_pass_sent",
                     # The send-backs of the suite read against the brief (`suite_against_the_brief.SENT_KEY`).
                     "brief_rules_sent")
#: Every version of the suite that was ever locked, `v1`, `v2`, ..., each next
#: to `vN.diff` - what changed from the version before. A lock replaces the
#: snapshot, so when QA repaired a reopened suite nothing showed what it
#: changed: one run's repair rewrote nine tests and no record said how.
LOCKS_DIR = f"{contract.HARNESS_DIR}/acceptance-locks"
RESULT_FILE = f"{contract.HARNESS_DIR}/acceptance-result.json"
#: Every saved measurement, one line each: when, what product (its fingerprint), and how it fared.
HISTORY_FILE = f"{contract.HARNESS_DIR}/acceptance-history.jsonl"

#: The file a QA stage writes, for a stack no pack covers, to say how its
#: suite runs: {"command": [...], "report": "path/to/junit.xml"}.
DECLARED_COMMAND_FILE = "run.json"

#: Directories inside the acceptance directory that are a runner's or an
#: interpreter's, not the suite's.
_NOT_THE_SUITE = NOT_THE_PRODUCT | {"test-results"}

OUTPUT_TAIL_CHARS = 3_000

Runner = Callable[[Sequence[str], str, str], dict[str, Any]]


# --- where it lives ---------------------------------------------------------

def _state(repo_root: str | Path) -> dict[str, Any]:
    try:
        data = json.loads((Path(repo_root) / STATE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_state(repo_root: str | Path, data: dict[str, Any]) -> None:
    path = Path(repo_root) / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def location(repo_root: str | Path) -> tuple[str, str] | None:
    """(project directory, acceptance directory inside it), or None."""
    record = contract.read(repo_root)
    if record:
        return str(record.get("project") or ""), str(record.get("acceptance_dir") or "acceptance")
    state = _state(repo_root)
    if state.get("project"):
        return str(state["project"]), str(state.get("acceptance_dir") or "acceptance")
    try:
        from app.tools.repository import pinned_project_directory

        project = pinned_project_directory(Path(repo_root))
    except Exception:  # noqa: BLE001
        project = None
    return (project, "acceptance") if project else None


def directory(repo_root: str | Path) -> Path | None:
    where = location(repo_root)
    if where is None:
        return None
    project, acceptance_dir = where
    return Path(repo_root) / project / acceptance_dir


def relative_directory(repo_root: str | Path) -> str:
    where = location(repo_root)
    return f"{where[0]}/{where[1]}" if where else ""


def suite_files(repo_root: str | Path) -> list[Path]:
    """The files the suite is made of: never its runner's report.

    A suite may write its JUnit report beside its tests. Locked with them,
    every run rewrote a locked file: measured on one run, each run of the
    suite was followed by "acceptance suite restored", the report put back
    as it was when the suite was locked.
    """
    root = directory(repo_root)
    if root is None or not root.is_dir():
        return []
    report = _the_report(repo_root)
    from app.analysis.walk import files_under

    return sorted(
        path for path in files_under(root, _NOT_THE_SUITE)
        if path.is_file() and not (set(path.relative_to(root).parts) & _NOT_THE_SUITE)
        and path != report and not (path.suffix == ".xml" and junit.read(path).tests)
    )


def _the_report(repo_root: str | Path) -> Path | None:
    """Where the suite's runner writes its report, or None."""
    try:
        command = _command(repo_root)
    except Exception:  # noqa: BLE001 - an unreadable declaration declares no report
        return None
    if command is None:
        return None
    _, report, project = command
    return Path(repo_root) / project / report


# --- criteria ---------------------------------------------------------------

def save_criteria(
    repo_root: str | Path, criteria: list[Criterion], deferred: dict[str, str] | None = None
) -> None:
    from app.acceptance.criteria import as_records, render

    state = _state(repo_root)
    where = location(repo_root)
    if where:
        state["project"], state["acceptance_dir"] = where
    state["criteria"] = as_records(criteria)
    state["deferred"] = dict(deferred or state.get("deferred") or {})
    _save_state(repo_root, state)
    doc = Path(repo_root) / "docs" / "acceptance_criteria.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(render(criteria, state["deferred"]), encoding="utf-8")


def criteria(repo_root: str | Path) -> list[Criterion]:
    return from_records(_state(repo_root).get("criteria"))


def deferred(repo_root: str | Path) -> dict[str, str]:
    return dict(_state(repo_root).get("deferred") or {})


def defer(repo_root: str | Path, reasons: dict[str, str]) -> None:
    """Record criteria that will not be proven by the suite, each with why."""
    if not reasons:
        return
    current = criteria(repo_root)
    merged = {**deferred(repo_root), **reasons}
    save_criteria(repo_root, current, merged)


def undefer_what_a_test_now_carries(repo_root: str | Path) -> list[str]:
    """Take off the deferred list the criteria some test's title now carries; the ids taken off. Never raises.

    QA defers a criterion when no test names it. Measured on a held-out run: QA deferred AC-14 and AC-15 in its first
    round, wrote two tests titled `[AC-14][AC-15]` in a later one, and the deferral stayed - the suite locked with a
    note saying the reason no longer held, and the release listed both as shipped unproven. Called as the suite is
    locked, so a deferral the harness makes later, for a criterion whose test fails, is not touched.

    A deferral the harness made because the tests it judged cannot pass is kept while those tests stand as they were
    judged - not sent for repair, not rewritten, not renamed. Measured on one run: a dispute ruled two tests wrong past
    the reclassification cap, their criteria were deferred, and the next lock took the deferrals off because another
    test - repaired for its own fault - carried one of the ids in its title; fixers then worked a right product for 283
    more model calls.
    """
    try:
        carried = coverage(repo_root)
        state = _state(repo_root)
        judged = state.get(JUDGED_UNPASSABLE) or {}
        sent = {str(name) for name in state.get("repairing") or []}
        now = _test_bodies(repo_root) if judged else {}

        def still_as_judged(cid: str) -> bool:
            tests = judged.get(cid) or {}
            return bool(tests) and all(
                name not in sent and (_the_body_of(name, now) or "").strip() == str(body).strip()
                for name, body in tests.items())

        stale = sorted(cid for cid, why in deferred(repo_root).items()
                       if carried.get(cid) and not (str(why).startswith(DEFERRED_BY_THE_HARNESS) and still_as_judged(cid)))
        if stale:
            undefer(repo_root, stale)
        return stale
    except Exception:  # noqa: BLE001 - a deferral that stays is what it was
        return []


def _the_body_of(name: str, bodies: Mapping[str, str]) -> str | None:
    """A test's code by its name, or by its name without the case a runner adds to it; None when neither is there."""
    from app.acceptance.repair_outcome import its_own_name

    return bodies.get(name, bodies.get(its_own_name(name)))


#: Where the tests a deferral was judged on are kept, each with its code as judged, by criterion.
JUDGED_UNPASSABLE = "judged_unpassable"
#: And the files each of those tests was judged in, by criterion and test (LF.2576).
JUDGED_IN_FILES = "judged_unpassable_files"


def record_judged_unpassable(repo_root: str | Path, judged: dict[str, list[str]]) -> None:
    """Keep, for each deferred criterion, the tests it was judged unpassable on and their code as it stands. Never raises."""
    try:
        from app.acceptance import which_file

        bodies = _test_bodies(repo_root)
        state = _state(repo_root)
        kept = dict(state.get(JUDGED_UNPASSABLE) or {})
        in_files = dict(state.get(JUDGED_IN_FILES) or {})
        for cid, names in judged.items():
            # One case of a parametrized test is known by the case, and kept with the test's code.
            found = {name: body for name in dict.fromkeys(names) if (body := _the_body_of(name, bodies)) is not None}
            if found:
                kept[cid] = found
                in_files[cid] = {name: files for name in found if (files := which_file.told(repo_root, name))}
        state[JUDGED_UNPASSABLE], state[JUDGED_IN_FILES] = kept, in_files
        _save_state(repo_root, state)
    except Exception:  # noqa: BLE001 - without the record the lock decides as before
        pass


def tests_ruled_wrong(repo_root: str | Path) -> dict[str, str]:
    """Each locked test whose criterion is deferred because the test itself cannot pass whatever is built, by name, with
    that criterion's id; {} when none. Never raises.

    Such a test fails on any product, so a CI file that runs it is red on its first push: measured on two delivered
    products. A deferral the harness made because the product could not be made to pass is not one of them.
    """
    try:
        reasons = deferred(repo_root)
        judged = _state(repo_root).get(JUDGED_UNPASSABLE) or {}
        return {str(name): cid for cid, tests in judged.items()
                if str(reasons.get(cid) or "").startswith(DEFERRED_BY_THE_HARNESS[1]) for name in tests or {}}
    except Exception:  # noqa: BLE001 - nothing ruled wrong is known
        return {}


def files_ruled_wrong_in(repo_root: str | Path) -> dict[str, list[str]]:
    """{test of `tests_ruled_wrong`: the files it was ruled wrong in}; one ruled on before files were kept is left out."""
    try:
        kept = _state(repo_root).get(JUDGED_IN_FILES) or {}
        found: dict[str, list[str]] = {}
        for name in tests_ruled_wrong(repo_root):
            for files in kept.values():
                found[name] = [*found.get(name, []), *(files.get(name) or [])]
        return {name: files for name, files in found.items() if files}
    except Exception:  # noqa: BLE001 - known by the title alone, as before
        return {}


def undefer(repo_root: str | Path, ids: list[str]) -> None:
    """Take criteria off the deferred list: a later measurement proved them (`last_try_on_deferred`)."""
    state = _state(repo_root)
    state["deferred"] = {c: why for c, why in (state.get("deferred") or {}).items() if c not in set(ids)}
    if state.get(JUDGED_UNPASSABLE):
        state[JUDGED_UNPASSABLE] = {c: t for c, t in state[JUDGED_UNPASSABLE].items() if c not in set(ids)}
    _save_state(repo_root, state)
    from app.acceptance.criteria import render

    doc = Path(repo_root) / "docs" / "acceptance_criteria.md"
    if doc.parent.is_dir():
        doc.write_text(render(criteria(repo_root), state["deferred"]), encoding="utf-8")


def deferrals_a_measurement_disproves(repo_root: str | Path, measured: Mapping[str, Any] | None, *,
                                      kinds: Sequence[str] | None = None) -> dict[str, str]:
    """{criterion: why it was deferred} for each deferral the harness made - its reason beginning with one of `kinds` -
    that `measured` (a run of the suite as `last_result` keeps it) disproves: every locked test whose name carries the
    criterion ran in it and passed. `kinds` is every deferral the harness makes (`DEFERRED_BY_THE_HARNESS`) unless
    given. {} when none, or the run did not run cleanly. Never raises.

    Measured on one run: two criteria were deferred as "its locked test cannot pass whatever is built", and the
    release's own run passed both tests - yet both shipped deferred, the release saying only that their tests pass. A
    QA deferral (`kinds` leaves it out) is a judgement about scope, not a measurement, and stays.
    """
    try:
        if not measured or not measured.get("ran") or measured.get("problem"):
            return {}
        entries = measured.get("criteria") or {}
        declared = [name for _, name in declared_tests(repo_root)]
        disproved: dict[str, str] = {}
        for cid, why in deferred(repo_root).items():
            if not str(why).startswith(tuple(kinds or DEFERRED_BY_THE_HARNESS)):
                continue
            ran = [(str(test.get("name") or ""), test.get("outcome"))
                   for test in (entries.get(cid) or {}).get("tests") or []]
            if not ran or any(outcome != "passed" for _, outcome in ran):
                continue
            carrying = [name for name in declared if cid in junit.tags_in(name)]
            if not all(any(got == name or got.endswith(name) or name in got for got, _ in ran) for name in carrying):
                continue
            disproved[cid] = str(why)
        return disproved
    except Exception:  # noqa: BLE001 - a deferral that stays is what it was
        return {}


def judged_again(repo_root: str | Path, result: AcceptanceResult) -> AcceptanceResult:
    """The same run of the suite read against the deferrals as they stand now, kept as the last result (no new entry in
    the history: nothing was run again)."""
    judged = _judged(repo_root, result, False)
    _keep_the_result(repo_root, judged)
    return judged


# --- coverage ---------------------------------------------------------------

#: A test declared with a free-text title: `test('[AC-3] ...')`, `it("...")`,
#: `test.describe('...')`, Go/Rust/Java names are identifiers like Python's.
_TITLED = re.compile(r"\b(?:test|it|describe|scenario)(?:\.\w+)*\(\s*" + suite_parts.TITLE)
_NAMED = re.compile(r"\b(?:def|func|fn|void|function)\s+(\w*(?:test|Test|TEST)\w*)")


def declared_tests(repo_root: str | Path) -> list[tuple[str, str]]:
    """(file, test name) for every test the suite's files declare."""
    root = Path(repo_root)
    found: list[tuple[str, str]] = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        shown = path.relative_to(root).as_posix()
        for match in _TITLED.finditer(text):
            found.append((shown, suite_parts.said(match.group(2))))
        for match in _NAMED.finditer(text):
            found.append((shown, match.group(1)))
    return found



#: A runner's progress line: one mark per finished test, perhaps a percentage.
_PROGRESS_LINE = re.compile(r"^([.FEsxX]+)\s*(?:\[\s*\d+%\])?$")


def the_test_that_did_not_finish(repo_root: str | Path, output: str) -> str:
    """The test running when the suite was stopped - after the last one its progress marks - or "".

    One run's suite timed out with `FFF.F.F.FFF.` and nothing else: twelve
    tests had finished, the thirteenth ran the product's start script and never
    returned, and QA, not told which, decided the product was missing. Only
    for a runner that prints a mark per test, in the order the files declare.
    """
    marks = sum(
        len(match.group(1))
        for line in (output or "").splitlines()
        if (match := _PROGRESS_LINE.match(line.strip()))
    )
    tests = declared_tests(repo_root)
    if not marks or marks >= len(tests):
        return ""
    where, name = tests[marks]
    return f"`{name}` in `{where}`"


#: A finding that a test fails because the product does not have something yet.
_THE_PRODUCT_LACKS = re.compile(
    r"\b(?:(?:is|are)\s+not\s+(?:yet\s+)?implemented|not\s+yet\s+(?:implemented|built)|"
    r"(?:fails?|failing|returns?|answers?)\s+(?:with\s+)?(?:a\s+)?404|has\s+not\s+been\s+built)\b",
    re.I,
)
#: A finding about the test itself, which stays whatever else it says.
_THE_TEST_IS_AT_FAULT = re.compile(
    r"\b(?:assert\w*|weak|lenient|too\s+loose|wrong\s+(?:thing|criterion|endpoint|status)|contradict\w*|"
    r"no\s+test|missing\s+(?:a\s+)?test|named?|should\s+(?:check|test|assert|expect)|expects?\s+the\s+wrong|"
    r"flak\w*|never\s+(?:fails|finishes|returns))\b",
    re.I,
)


def findings_about_the_suite(findings: list[str]) -> list[str]:
    """The review findings that are about the tests: one saying only that a test fails because the product lacks it is dropped.

    The suite is written before the product, and its tests are meant to fail
    now. One run's QA lead sent the suite back with fifteen findings, every one
    "test_acN fails with 404 because ... is not implemented", and QA, sent back
    with them, tried again to write the product. A finding that also faults the
    test - a weak assertion, a wrong name, a contradiction - is kept.
    """
    return [
        finding for finding in findings
        if not _THE_PRODUCT_LACKS.search(finding) or _THE_TEST_IS_AT_FAULT.search(finding)
    ]

def coverage(repo_root: str | Path) -> dict[str, list[str]]:
    """Each criterion and change-request id, with the names of the tests that carry it; a criterion about the suite
    itself is carried by the harness's own run of any suite that has a test (LF.2484)."""
    from app.acceptance import about_the_suite

    covered: dict[str, list[str]] = {}
    for _, name in declared_tests(repo_root):
        for tag in junit.tags_in(name):
            covered.setdefault(tag, []).append(name)
    for criterion in criteria(repo_root) if covered else ():
        if criterion.id not in covered and about_the_suite.is_about_the_suite(criterion.text):
            covered[criterion.id] = [about_the_suite.PROVEN_BY]
    return covered


def gaps(repo_root: str | Path) -> list[str]:
    """Problems with the suite as written: criteria nothing tests, ids nothing defines.

    A criterion whose sprint has not started is not yet due, so its missing test is no gap: where the suite is written
    a sprint at a time it is written at that sprint's start (LF.1266). The release records everything due.
    """
    known = {c.id for c in criteria(repo_root)}
    from app.acceptance import sprint_scope

    excused = set(deferred(repo_root)) | set(sprint_scope.not_yet_due(repo_root))
    covered = coverage(repo_root)
    problems = [
        f"{c.id} (\"{c.text}\") has no test whose name carries `{c.id}`. "
        f"Write a test for it - or, where a test already checks exactly what it says, add its id to that "
        "test's name as the naming rule says."
        for c in criteria(repo_root)
        if c.id not in covered and c.id not in excused
    ]
    change_requests = set(_state(repo_root).get("change_requests") or [])
    for tag, names in sorted(covered.items()):
        if tag.startswith("AC-") and tag not in known:
            problems.append(f"`{names[0]}` names {tag}, which is not a criterion of this product.")
        if tag.startswith("CR-") and tag not in change_requests:
            problems.append(f"`{names[0]}` names {tag}, which is not an open change request.")
    return problems


# --- the lock ---------------------------------------------------------------

def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lock(repo_root: str | Path) -> dict[str, str]:
    """Freeze the suite as it stands, keeping it as a new version. Returns {relative path: checksum}."""
    root = Path(repo_root)
    # A test the runner would never collect - in a definition a later one of the same name replaces - is renamed into
    # view before the suite is frozen with it (LF.2204).
    rename_definitions_a_later_one_replaces(repo_root)
    # A browser test's one-off read of the page is retried, not raced: frozen in that form (LF.2316).
    retry_reads_made_once(repo_root)
    snapshot = root / SNAPSHOT_DIR
    before = _the_files_of(snapshot)
    shutil.rmtree(snapshot, ignore_errors=True)
    checksums: dict[str, str] = {}
    for path in suite_files(repo_root):
        relative = path.relative_to(root).as_posix()
        checksums[relative] = _digest(path)
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    state = _state(repo_root)
    state["lock"] = checksums
    state["lock_version"] = _keep_this_version(root, snapshot, before)
    # The repair's record goes with the repair (`suite_repair`), and so do the stores it replaced.
    # So does a sprint's addition (`by_sprint`): this version is the base the next one adds to.
    for key in ("repairing", "before_repair", "repair_bodies", "repair_best", "adding", *ONCE_AT_THE_LIMIT):
        state.pop(key, None)
    (root / BEFORE_THE_SEND_BACK).unlink(missing_ok=True)
    _save_state(repo_root, state)
    from app.acceptance import suite_repair

    suite_repair.closed(repo_root)
    from app.stacks import existing_project

    existing_project.adopt_the_suite_s_command(repo_root, _command(repo_root))
    # A reopened suite's findings go to its writers first, not compared with the rounds before this lock.
    from app.acceptance import check_findings

    check_findings.forgotten(repo_root)
    return checksums


def rename_definitions_a_later_one_replaces(repo_root: str | Path) -> list[str]:
    """Give each suite definition holding a test that a later one of the same name replaces a name of its own.

    The runner collects only the later, so every test in the earlier never runs (`shadowed_definitions`, LF.2204).
    Returns what was renamed. Never raises.
    """
    from app.acceptance import shadowed_definitions

    try:
        return shadowed_definitions.rename_in(suite_files(repo_root), Path(repo_root))
    except Exception:  # noqa: BLE001 - the suite stays as written
        logger.debug("Could not rename replaced suite definitions", exc_info=True)
        return []


def retry_reads_made_once(repo_root: str | Path) -> int:
    """Assert each one-off page read of the browser suite by retrying it (`stacks.page_reads`); how many. Never raises."""
    from app.stacks import page_reads

    rewritten = 0
    try:
        for path in suite_files(repo_root):
            if path.suffix.lower() not in (".js", ".ts", ".mjs", ".cjs"):
                continue
            text, count = page_reads.retrying(path.read_text(encoding="utf-8"))
            if count:
                path.write_text(text, encoding="utf-8")
                rewritten += count
        if rewritten:
            logger.info("%d one-off page read(s) in the suite are now retried until they match", rewritten)
    except (OSError, UnicodeDecodeError):
        logger.debug("Could not rewrite the suite's one-off reads", exc_info=True)
    return rewritten


#: The mark in `repairing` for a repair that adds criterion ids to the names of tests it could not list first.
NAMING_REPAIR = "(criterion ids added to test names)"
#: How the deferrals the harness makes begin (`escalation`, `defer_what_is_beyond_repair`), as against a reason QA gave.
DEFERRED_BY_THE_HARNESS = ("could not be made to pass", "its locked test cannot pass")
#: How a deferral begins when the criterion's locked test was judged faulty - it fails whatever is built - and not the
#: product (`defer_what_is_beyond_repair`); the README says so instead of "do not rely on it" (LF.2104).
JUDGED_A_FAULTY_TEST = "its locked test cannot pass whatever is built"
#: How a deferral begins when a later sprint's tests could not be written and its addition was left out
#: (`acceptance_nodes`): the criterion is unproven by the harness's own failure, not by a judgement of scope.
TESTS_NOT_WRITTEN = "its tests could not be written for its sprint"


#: Where QA's "the product is at fault" claims are kept in the suite's state (`graph.product_at_fault._CLAIMS`).
PRODUCT_AT_FAULT_CLAIMS = "product_at_fault_claims"
#: A Python test function or method and its body, to the next definition at any depth, class or top-level line.
#: Measured on one run: written at column 0 only, it found no test of a suite written as classes, so the tests a
#: deferral was judged on were never recorded and the next lock took the deferral off.
_A_PYTHON_TEST_BODY = re.compile(
    r"^[ \t]*(?:async\s+)?def\s+(test_\w+)\s*\(.*?(?=^[ \t]*(?:async\s+)?def\s|^[ \t]*class\s|^(?=\S)(?!\))|\Z)",
    re.M | re.S)


def _test_bodies(repo_root: str | Path) -> dict[str, str]:
    """Each acceptance test's own code by its name: the spec's title, or a Python test function's name."""
    found = {name: body for name, (body, _) in _the_tests_sources(repo_root).items()}
    for path in suite_files(repo_root):
        if path.suffix.lower() != ".py":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in _A_PYTHON_TEST_BODY.finditer(text):
            found.setdefault(match.group(1), match.group(0))
    return found


def test_bodies(repo_root: str | Path) -> dict[str, str]:
    """Each acceptance test's own code by its name, as it is now."""
    return _test_bodies(repo_root)


def tests_left_unrepaired(repo_root: str | Path, result: Any = None,
                          written: dict[str, str] | None = None, still_found: Sequence[str] | None = None) -> list[str]:
    """The tests a repair was sent for whose code it has not changed, as one problem; [] when none or no repair is open.

    `written` is each test's code as the writers left it (`test_bodies` before the harness put anything back): a test
    they changed and the harness then put back is not one they left unchanged. Measured on one run: a put-back of the
    lock restored three rewritten tests, and the writers were told they "had not changed" them.

    Measured on one run: a repair sent for three tests a dispute ruled wrong changed one file and left two of the
    three as they were; locked again, the ruled-wrong test failed the rest of the run and a right product was escalated.

    A test `result` shows passing is repaired whatever its own code: measured on one run, the fault was a shared
    fixture, the repair fixed the fixture, the three tests passed - and were sent back twice as "not changed".

    `still_found` is what the harness's checks that can reopen a suite find now, on `result`. A test sent on those
    checks' finding alone, which none of them names any more, needed no change and is not named here
    (`tests_whose_finding_no_longer_holds`). Measured on one run: a check misread a right locked test, was corrected
    while the repair was open and no longer named it - and the writers were sent back four times, over 45 minutes,
    to change it. A test a judgement sent (a dispute's ruling, a reviewer's finding) cannot be judged again by a check,
    and is named as before.
    """
    left, _ = _unchanged_since_sent(repo_root, result, written, still_found)
    if not left:
        return []
    return [
        "This repair was sent for " + ", ".join(f"`{name}`" for name in left) + " and has not changed "
        + ("it" if len(left) == 1 else "them") + ": each is exactly as it was locked. Repair each as its finding says - "
        "the fault named is in that test's own code."
    ]


def tests_whose_finding_no_longer_holds(repo_root: str | Path, result: Any = None,
                                        written: dict[str, str] | None = None,
                                        still_found: Sequence[str] | None = None) -> list[str]:
    """The tests sent for repair on the harness's checks, left as they were, that no check in `still_found` names
    now: settled as needing no change; [] when none. As for `tests_left_unrepaired`, which leaves these out."""
    return _unchanged_since_sent(repo_root, result, written, still_found)[1]


def _unchanged_since_sent(repo_root: str | Path, result: Any, written: dict[str, str] | None,
                          still_found: Sequence[str] | None) -> tuple[list[str], list[str]]:
    """The tests sent for repair the writers left as they were: those still to repair, and those whose finding no
    longer holds (only with `still_found`, on a measurement of the tests)."""
    from app.acceptance import suite_repair

    state = _state(repo_root)
    sent = suite_repair.sent(repo_root)
    if not sent:
        return [], []
    # A test QA examined and says is right - the product is at fault (`graph.product_at_fault`) - is left unchanged
    # on purpose, and is judged by that claim, not here.
    vouched = " ".join(str(claim) for claim in state.get(PRODUCT_AT_FAULT_CLAIMS) or ())
    now = _test_bodies(repo_root)
    passing = _passing_names(result)
    by_the_writers = now if written is None else written
    left = [name for name, body in sent.items()
            if name in now and now[name].strip() == str(body).strip() and name not in vouched
            and name in by_the_writers and by_the_writers[name].strip() == str(body).strip()
            and not _is_among(name, passing)]
    if not left or still_found is None or not _measured_the_tests(result):
        return left, []
    on_the_checks = suite_repair.sent_on_the_checks(repo_root)
    settled = [name for name in left
               if name in on_the_checks and not any(_a_finding_names(repo_root, str(f), name) for f in still_found)]
    return [name for name in left if name not in settled], settled


def _measured_the_tests(result: Any) -> bool:
    """Whether `result` ran the tests on a product that started: what a check that measures a test needs."""
    from app.acceptance import suite_repair

    try:
        return bool(result.ran) and not suite_repair.did_not_start(result)
    except Exception:  # noqa: BLE001 - nothing known to be measured
        return False


def _a_finding_names(repo_root: str | Path, finding: str, name: str) -> bool:
    """Whether a check's finding is about the test `name`: by its name, or by the file and lines it gives."""
    if name in finding:
        return True
    try:
        return name in _the_tests_at(repo_root, finding)
    except Exception:  # noqa: BLE001 - a finding that cannot be placed may be about any test
        return True


def what_a_put_back_undid(repo_root: str | Path, written: dict[str, str]) -> str:
    """The tests a repair was sent for that the writers changed and a put-back returned to their code as the repair
    began, as one line for the writers; "" when none. `written` is as for `tests_left_unrepaired`."""
    from app.acceptance import suite_repair

    sent = suite_repair.sent(repo_root)
    if not written or not sent:
        return ""
    now = _test_bodies(repo_root)
    undone = sorted(name for name, body in sent.items()
                    if name in now and now[name].strip() == str(body).strip()
                    and (name not in written or written[name].strip() != str(body).strip()))
    if not undone:
        return ""
    return (
        "The harness's put-back returned " + ", ".join(f"`{name}`" for name in undone)
        + (" to the code it had when the repair began: the change made to it was" if len(undone) == 1 else
           " to the code they had when the repair began: the changes made to them were")
        + " undone by the harness, not left out. Repair "
        + ("it" if len(undone) == 1 else "each") + " again on the version put back, as its finding says."
    )


def _passing_names(result: Any) -> list[str]:
    """The names a measurement shows passing; [] when there is none. Never raises."""
    try:
        return [str(test.name) for test in result.report.tests if test.outcome == "passed"]
    except Exception:  # noqa: BLE001 - no measurement, nothing known to pass
        return []


def _is_among(name: str, reported: list[str]) -> bool:
    """Whether a test known by its own name is one of the runner's reported names (`file::name`, `a.b.name`, `x › name`)."""
    return any(r == name or r.endswith((f"::{name}", f".{name}", f" › {name}", f" {name}")) for r in reported)


def repairing(repo_root: str | Path, tests: list[str], *, began: dict[str, str] | None = None,
              on: str | None = None) -> None:
    """Record the tests a reopened suite is being repaired for, until it is locked again.

    `began` is each test's code as the repair began (`test_bodies`), for a caller that has already changed them.
    `on` is what sent them (`suite_repair.ON_THE_CHECKS` or `ON_A_JUDGEMENT`), when the caller knows.
    """
    from app.acceptance import suite_repair

    state = _state(repo_root)
    state["repairing"] = sorted({*state.get("repairing", []), *(str(t) for t in tests if str(t).strip())})
    _save_state(repo_root, state)
    # Each named test's code as the repair began, so the lock can tell one it never changed (`tests_left_unrepaired`),
    # and - at the first - what the locked suite measured before anything was changed (`a_repair_that_made_it_worse`).
    suite_repair.opened(repo_root, [str(name) for name in tests],
                        began if began is not None else _test_bodies(repo_root), on=on)


def a_repair_that_made_it_worse(repo_root: str | Path, result: AcceptanceResult) -> str:
    """What a repair of a locked suite lost, measured against the suite before it; "" when it lost nothing.

    Measured on two runs: a repair sent for a few tests went from one open problem to three, and another dropped
    twenty browser tests from the run; one ended with a criterion deferred and its hidden test failed. A repair may
    change the tests it was sent for; it may not leave the suite running or passing less than it did.
    """
    from app.acceptance import suite_repair

    before = suite_repair.before(repo_root)
    if not before or not is_being_repaired(repo_root) or not result.ran:
        return ""
    tests, passed = _counted(result)
    # Against the better of the suite before the repair and the repair's best version so far: measured on one run, a
    # version that passed fewer than the best but more than before stayed, and was locked at the limit.
    best = the_best_of_the_repair(repo_root)
    if suite_repair.no_worse_than(repo_root, result, before) and (
            not best or suite_repair.no_worse_than(repo_root, result, best)):
        return ""
    changed = best.get("changed") or []
    came_back = (
        "The repair's best measured version so far has been put back: the suite as it was when it ran "
        f"{best.get('tests')} test(s) and {best.get('passed')} passed, with the changes made up to then"
        + (" (to " + ", ".join(f"`{name}`" for name in changed) + ")" if changed else "")
        + ". Build on that version."
        if best else "The suite as it was locked has been put back."
    )
    # A best version is never worse than the suite before the repair, so it is the bar whenever one is kept.
    than = (f"where its best measured version ran {best.get('tests')} and {best.get('passed')} passed" if best else
            f"where before the repair it ran {before.get('tests')} and {before.get('passed')} passed")
    return (
        f"The repair left the suite worse than it was: it now runs {tests} test(s) and {passed} pass, {than}. "
        f"{came_back} Change only the tests named for repair, and keep every other test running as it was."
    )


def _run_and_passed(passed: int, failed: int) -> tuple[int, int]:
    """(tests run, tests passed): the one count every comparison of a repair's versions uses. A skipped test did not
    run. Found in the suite-repair design review: the suite before a repair was counted without its skipped tests and
    each repaired version with them, so a repair that made failing tests skip read as no worse and could be kept as
    the best."""
    return passed + failed, passed


def _counted(result: AcceptanceResult) -> tuple[int, int]:
    """(tests run, tests passed) of a measurement (`_run_and_passed`)."""
    return _run_and_passed(result.report.passed, result.report.failed)


def a_repair_ran_fewer_tests(repo_root: str | Path, result: AcceptanceResult) -> bool:
    """Whether the suite under repair runs fewer tests than it was locked with: a repair that took cases out of a test
    it was sent for is read by the QA lead, never locked again on the checks alone (LF.2468)."""
    from app.acceptance import suite_repair

    return result.ran and _counted(result)[0] < int(suite_repair.before(repo_root).get("tests") or 0)


def the_best_of_the_repair(repo_root: str | Path) -> dict[str, Any]:
    """What the kept best version of a suite under repair measured ({"tests", "passed", "changed"}); {} when none."""
    from app.acceptance import suite_repair

    if is_locked(repo_root):
        return {}
    return suite_repair.best(repo_root)


def keep_the_best_of_the_repair(repo_root: str | Path, result: AcceptanceResult, *, put_back: bool = False) -> bool:
    """Record the suite as it stands as the repair's next measured version, and keep it as the best when `result`
    measured it no worse than the suite before the repair and than the best kept so far: no fewer tests run, no fewer
    passing, with the product started. Whether it was kept. `put_back` when the harness, not the writers, left it.

    A version that lost a test it was not sent for is never kept: a loss of tests is not a gain. A suite no
    different from its lock is not kept either: the lock is what comes back without one. No model call. Never raises.
    """
    from app.acceptance import suite_repair

    if not is_being_repaired(repo_root):
        return False
    return suite_repair.measured(repo_root, result,
                                 by=suite_repair.BY_A_PUT_BACK if put_back else suite_repair.BY_THE_WRITERS)


def put_back_the_best_of_the_repair(repo_root: str | Path) -> list[str]:
    """Put back the repair's best measured version (`keep_the_best_of_the_repair`), or the suite as last locked when
    none is kept. One line per file."""
    if best := the_best_of_the_repair(repo_root):
        return _put_back_from(Path(repo_root), Path(repo_root) / best["files"],
                              "is back as the repair's best measured version")
    return put_back_the_suite_before_the_repair(repo_root)


def put_back_the_suite_before_the_repair(repo_root: str | Path) -> list[str]:
    """Put back every file of the suite as it was last locked, and remove what was added since. One line per file."""
    return _put_back_from(Path(repo_root), Path(repo_root) / SNAPSHOT_DIR, "is back as it was locked")


def _put_back_from(root: Path, kept_in: Path, said: str) -> list[str]:
    """Every file of the suite as kept under `kept_in`, and what was added since removed. One line per file."""
    if not kept_in.is_dir():
        return []
    kept = {path.relative_to(kept_in).as_posix() for path in kept_in.rglob("*") if path.is_file()}
    repairs = []
    for relative in sorted(kept):
        target = root / relative
        source = kept_in / relative
        if target.is_file() and _digest(target) == _digest(source):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        repairs.append(f"{relative} {said}.")
    for path in suite_files(root):
        relative = path.relative_to(root).as_posix()
        if relative not in kept:
            path.unlink(missing_ok=True)
            repairs.append(f"{relative} was added by the repair and has been removed.")
    return repairs


def _declared_in(text: str) -> set[str]:
    return {suite_parts.said(m.group(2)) for m in _TITLED.finditer(text or "")} | {m.group(1) for m in _NAMED.finditer(text or "")}


def _skipped_in(text: str) -> set[str]:
    return {suite_parts.said(m.group(2)) for m in _WRITTEN_SKIPPED.finditer(text or "")}


def tests_a_repair_would_drop(repo_root: str | Path, relative_path: str, content: str) -> list[str]:
    """The tests this file had when the suite was last locked that `content` drops, other than those under repair.

    Only while a reopened suite is being repaired. One run's repair, sent for
    one test, wrote the file back with that test alone in it: the seventeen
    other criteria lost their tests, and the suite went back for all of them.
    """
    state = _state(repo_root)
    if "lock" in state or "repairing" not in state:
        return []
    locked_version = Path(repo_root) / SNAPSHOT_DIR / relative_path
    if not locked_version.is_file():
        return []
    try:
        locked_text = locked_version.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    # A skipped stub holds no check to keep, and a test made into one is removed: measured on one run, a repair
    # refused for removing tests wrote them back as empty `test.skip(...)`, and was then refused removing those.
    before = _declared_in(locked_text) - _skipped_in(locked_text)
    under_repair = set(state.get("repairing") or [])
    # A repair that adds an id to a name drops the old name: only one that leaves fewer tests is dropping any.
    if NAMING_REPAIR in under_repair and len(_declared_in(content) - _skipped_in(content)) >= len(before):
        return []
    return sorted(
        name for name in before - (_declared_in(content) - _skipped_in(content))
        if not any(name == test or name in test or test in name for test in under_repair)
    )


#: How few of a repaired test's assertions may remain, as a share of what it had: a repair may drop the wrong one.
LEAST_ASSERTIONS_KEPT = 0.5


#: A Python test function, at any indent (inside a `Test` class too): its name.
_A_PYTHON_TEST = re.compile(r"^[ \t]*(?:async[ \t]+)?def[ \t]+(test_\w+)[ \t]*\(", re.M)
#: A Python assertion: an `assert` statement or a `pytest.raises` block.
_A_PYTHON_ASSERTION = re.compile(r"^[ \t]*assert\b|\bpytest\.raises\s*\(", re.M)


def _the_tests_of(text: str) -> tuple[str, dict[str, str]]:
    """A suite file as its text before the first test, and {title: the test's text} for each test after.

    A JavaScript test by its `test(` call and title; a Python one by its `def test_...` name. Measured on the held-out
    family: its suite was Python, nothing here matched, the whole file read as text before the first test, and a
    repair that changed only its own tests was reviewed whole as though it had changed everything.
    """
    starts = [m.start() for m in _A_TEST_CALL.finditer(text)]
    titles = None
    if not starts:
        found = list(_A_PYTHON_TEST.finditer(text))
        # A test begins at its decorators: read at its `def`, they were the test's above it (LF.2467).
        begins = [(test.title, test.start) for test in suite_parts.function_tests(text) or []]
        starts = [at for _, at in begins] or [m.start() for m in found]
        titles = [title for title, _ in begins] or [m.group(1) for m in found]
    if not starts:
        return text, {}
    tests: dict[str, str] = {}
    for at, start in enumerate(starts):
        block = text[start:starts[at + 1] if at + 1 < len(starts) else len(text)]
        if titles is not None:
            tests[titles[at]] = block
            continue
        tests[suite_parts.title_of_the_call(block) or f"#{at}"] = block
    return text[:starts[0]], tests


def _assertions_in(block: str) -> int:
    """How many checks a test's text makes: `expect(` calls, or Python's `assert` lines and `pytest.raises`."""
    return block.count("expect(") + len(_A_PYTHON_ASSERTION.findall(block))


#: An error a program raises in its own code - not an assertion: a name, an attribute or a call it got wrong.
_A_CODE_ERROR = re.compile(r"\b(?:AttributeError|TypeError|NameError|ReferenceError|UnboundLocalError|SyntaxError)\b")
#: A line that asserts, in the runners the packs use: `assert`, `expect(...)`, `assertEqual(...)`, `.should`.
_ASSERTS = re.compile(r"\bassert\b|\bexpect\s*(?:\.\s*poll\s*)?\(|\bassert[A-Z_]\w*\s*\(|\.should\b")


def _failed_on_its_own_code(repo_root: str | Path, title: str, file_name: str) -> bool:
    """Whether the last measurement failed test `title` on an error its own code raised in `file_name`."""
    for criterion in (last_result(repo_root).get("criteria") or {}).values():
        for test in (criterion or {}).get("tests") or []:
            name = str(test.get("name") or "")
            if test.get("outcome") == "failed" and (name == title or name.endswith(title) or title.endswith(name)):
                message = str(test.get("message") or "")
                return bool(_A_CODE_ERROR.search(message)) and f"{file_name}:" in message
    return False


def _its_assertions(block: str) -> list[str]:
    return [" ".join(line.split()) for line in block.splitlines() if _ASSERTS.search(line)]


#: Where a helper is defined in a suite file's head: `def name(`, `function name(`, `const name = (` / `= async (`.
_A_HELPER = re.compile(r"^\s*(?:async\s+)?(?:def|function)\s+(\w+)\s*\(|^\s*(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?\(",
                       re.M)


def _helpers_of(head: str) -> dict[str, str]:
    """Each helper the head defines, by name, with its text up to the next one."""
    found = list(_A_HELPER.finditer(head))
    return {(m.group(1) or m.group(2)): head[m.start():(found[i + 1].start() if i + 1 < len(found) else len(head))]
            for i, m in enumerate(found)}


def _helpers_changed(before_head: str, after_head: str) -> set[str]:
    before, after = _helpers_of(before_head), _helpers_of(after_head)
    return {name for name, text in after.items() if name in before and before[name] != text}


def _a_repair_of_its_own_code(repo_root: str | Path, title: str, file_name: str, before: str, after: str,
                              changed_helpers: set[str] = frozenset()) -> bool:
    """Whether a change to a test no ruling named only mends the code that broke it, keeping every assertion.

    Measured on one run: four isolation tests failed on their own helper call (`'str' object has no attribute
    'function'`); the repair sent for five other tests mended their calls too, the put-back restored the broken
    calls, and the four failed again on any product. A test that failed on its own code and keeps each assertion
    word for word cannot have been loosened by the change.
    """
    kept = _its_assertions(after)
    if not (_its_assertions(before) and all(line in kept for line in _its_assertions(before))):
        return False
    # Or it calls a helper the repair changed: put back alone, it calls the new helper the old way. Measured on the
    # same run: the put-back kept the changed helper and restored the old calls, the four failed inside the helper
    # (401), and no longer on their own code - so the first rule never held again and the criterion was deferred.
    calls_a_changed_helper = any(re.search(rf"\b{re.escape(name)}\s*\(", after) for name in changed_helpers)
    return calls_a_changed_helper or _failed_on_its_own_code(repo_root, title, file_name)


def put_back_tests_the_repair_was_not_sent_for(repo_root: str | Path) -> list[str]:
    """Each test a repair changed though it was not sent for it, put back as it was locked; the titles. Never raises.

    Measured over the runs that lost a hidden test after a dispute: in 3 of 4 the repair that followed the ruling also
    rewrote tests no ruling named, and loosened them to what the product did - an exact name made a pattern, a link
    found by its text made any link, a dialog stubbed out - and the hidden tests of those very behaviours failed.
    A repair changes the tests it was sent for; every other test stays as the review approved it.
    """
    try:
        state = _state(repo_root)
        under_repair = [str(name) for name in state.get("repairing") or []]
        if "lock" in state or not under_repair or NAMING_REPAIR in under_repair:
            return []
        root = Path(repo_root)
        locked = _the_files_of(root / SNAPSHOT_DIR)
        put_back: list[str] = []
        for path in suite_files(repo_root):
            relative = path.relative_to(root).as_posix()
            if relative not in locked:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if text == locked[relative]:
                continue
            # A test's own code alone: a table or helper that stands beside a test is every test's that reads it, and
            # its correction is never put back as a change to the test above it (LF.2467).
            before_shared, before = suite_parts.read(locked[relative])
            after_shared, after = suite_parts.read(text)
            changed_helpers = _helpers_changed(before_shared, after_shared)
            changed = text
            for title, block in after.items():
                if title not in before or block == before[title] or title.startswith("#"):
                    continue
                if any(title == test or title in test or test in title for test in under_repair):
                    continue
                if _a_repair_of_its_own_code(repo_root, title, path.name, before[title], block, changed_helpers):
                    continue
                if changed.count(block) == 1:
                    changed = changed.replace(block, before[title], 1)
                    put_back.append(title)
            if changed != text:
                path.write_text(changed, encoding="utf-8")
        return put_back
    except Exception:  # noqa: BLE001 - the review reads the suite as it is
        return []


#: A comment line, as the languages of the packs write one (a Rust or PHP attribute, `#[...]`, is not): a check
#: commented out makes none.
_A_COMMENT_LINE = re.compile(r"^\s*(?://|#(?!\[)|/\*|\*)")


def _checks_in(path: str, block: str) -> list[str]:
    """Each line of a test's text that makes a check, spacing evened, read in its file's language
    (`LanguageSupport.assertion_lines`); in a language no row reads, by the spellings most runners share."""
    from app.analysis.stand_in_tests import row_for
    from app.stacks.languages import Gap

    row = row_for(path)
    patterns = ([re.compile(pattern) for pattern in row.assertion_lines]
                if row is not None and not isinstance(row.assertion_lines, Gap) else [_ASSERTS])
    return [" ".join(line.split()) for line in block.splitlines()
            if not _A_COMMENT_LINE.match(line) and any(pattern.search(line) for pattern in patterns)]


def checks_a_repair_dropped(path: str, locked: str, repaired: str) -> list[str]:
    """The checks a repair of one test in the file `path` took out, as the locked test wrote them; [] when the repaired
    test makes no fewer checks than it was locked with.

    A check rewritten is a check corrected, not taken out: only a test left making fewer checks has dropped any, and
    then every check of the locked test no longer in it is named (LF.2010).
    """
    before, after = _checks_in(path, locked), _checks_in(path, repaired)
    if len(after) >= len(before):
        return []
    left, gone = list(after), []
    for line in before:
        if line in left:
            left.remove(line)
        else:
            gone.append(line)
    return gone


def _same_test(title: str, name: str) -> bool:
    return bool(title) and bool(name) and (title == name or title in name or name in title)


def _tests_by_name(path: str, text: str) -> dict[str, str]:
    """{name: its text, to where the next test begins} for each test of a suite file, read in its language."""
    from app.analysis.shared_store_tests import tests_in

    found: dict[str, str] = {}
    for test in tests_in(path, text):
        found.setdefault(test.name, text[test.start:test.end])
    return found


def _repaired_tests_that_dropped_checks(repo_root: str | Path) -> list[tuple[str, str, str, str, list[str]]]:
    """(file, test, its text as locked, its text now, the checks dropped) for each test under repair that makes fewer
    checks than it was locked with, where the harness never showed its fault itself (`suite_repair.shown_by_the_harness`).
    """
    from app.acceptance import suite_repair

    state = _state(repo_root)
    under_repair = [str(name) for name in state.get("repairing") or []]
    if "lock" in state or not under_repair:
        return []
    shown = suite_repair.shown_by_the_harness(repo_root)
    root = Path(repo_root)
    locked = _the_files_of(root / SNAPSHOT_DIR)
    found = []
    for path in suite_files(repo_root):
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        if relative not in locked or text == locked[relative]:
            continue
        before, after = _tests_by_name(relative, locked[relative]), _tests_by_name(relative, text)
        for title, block in after.items():
            if title not in before or block == before[title]:
                continue
            if not any(_same_test(title, name) for name in under_repair) or any(_same_test(title, name) for name in shown):
                continue
            gone = checks_a_repair_dropped(relative, before[title], block)
            if gone:
                found.append((relative, title, before[title], block, gone))
    return found


def repairs_that_dropped_checks(repo_root: str | Path) -> list[str]:
    """A finding for each test under repair left making fewer checks than it was locked with, the harness never having
    shown that any of them cannot hold; [] when none. Never raises.

    Measured on one run: a dispute ruled two locked page tests wrong because the brief did not say the shown status
    changes at once - its judgement alone - and their repair deleted the check that the status shown changed. Each kept
    three of four checks, over the half the re-lock asked for, so the suite was locked again unread, and the product
    then failed the hidden tests of that very behaviour. A ruling may have what is wrong in a check corrected; what the
    test proves about its criterion stays unless the harness itself showed a check cannot hold.
    """
    try:
        return [
            f"`{relative}`: the repair of `{title}` left it making {len(_checks_in(relative, now))} check(s) where it was "
            f"locked with {len(_checks_in(relative, locked))}. No longer in it: "
            + "; ".join(f"`{line[:200]}`" for line in gone[:4])
            + ". What a locked test checks is what it proves about its criterion, and nothing the harness measured "
            "shows that these cannot hold for a product that meets it: a ruling that the test is wrong is a judgement, "
            "not that proof. Keep each of them, correcting what is wrong in it - check the same outcome in a way every "
            "product that meets the criterion passes (a looser locator or wording, a wait for the change to show, the "
            "outcome read where the criterion says it is seen). Take a check out only where the harness itself has "
            "shown it cannot hold. This is about the test, not the product."
            for relative, title, locked, now, gone in _repaired_tests_that_dropped_checks(repo_root)
        ]
    except Exception:  # noqa: BLE001 - the review reads the suite as it is
        return []


def put_back_tests_that_dropped_checks(repo_root: str | Path) -> list[str]:
    """Each test `repairs_that_dropped_checks` names, put back as it was locked; the titles. Never raises.

    At the review's limit the finding can no longer go back to the writers, and a test locked weaker than it was is the
    loss this guards against: it stays as locked, as a ruling past the dispute's cap does (LF.2010).
    """
    try:
        root = Path(repo_root)
        put_back = []
        for relative, title, locked, now, _ in _repaired_tests_that_dropped_checks(repo_root):
            path = root / relative
            text = path.read_text(encoding="utf-8", errors="replace")
            if text.count(now) == 1:
                path.write_text(text.replace(now, locked, 1), encoding="utf-8")
                put_back.append(title)
        return put_back
    except Exception:  # noqa: BLE001 - the review reads the suite as it is
        return []


def is_as_last_locked(repo_root: str | Path) -> bool:
    """Whether the suite's files are exactly those of its last lock; False with no lock kept. Never raises."""
    try:
        root = Path(repo_root)
        locked = _the_files_of(root / SNAPSHOT_DIR)
        now = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
               for path in suite_files(repo_root)}
        return bool(locked) and locked == now
    except Exception:  # noqa: BLE001 - then it is read as changed
        return False


def changed_since_the_lock(repo_root: str | Path) -> list[str]:
    """The suite's files (workspace-relative) new or changed since its last lock; every one with no lock kept.

    What a writing of the suite did, read from disk, whatever conversation did it. Never raises.
    """
    try:
        root = Path(repo_root)
        locked = _the_files_of(root / SNAPSHOT_DIR)
        changed = []
        for path in suite_files(repo_root):
            relative = path.relative_to(root).as_posix()
            if locked.get(relative) != path.read_text(encoding="utf-8", errors="replace"):
                changed.append(relative)
        return changed
    except Exception:  # noqa: BLE001 - then no file is named
        return []


def only_the_repaired_tests_changed(repo_root: str | Path) -> bool:
    """Whether a reopened suite differs from its last lock only in the tests sent for repair, each still a check.

    Measured on one run: a repair sent for one test fixed it in a minute; the full review that followed raised four
    new findings about other tests, and locking again took fourteen minutes. What the review approved at the lock is
    unchanged, so a repair that changed only its own tests - same files, same text before the tests, the same tests
    by title (so with their criterion tags), each changed one under repair and keeping at least half its assertions - is judged
    by the harness's checks alone. Never raises.
    """
    try:
        state = _state(repo_root)
        under_repair = [str(name) for name in state.get("repairing") or []]
        if "lock" in state or not under_repair:
            return False
        root = Path(repo_root)
        locked = _the_files_of(root / SNAPSHOT_DIR)
        now = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
               for path in suite_files(repo_root)}
        if not locked or set(locked) != set(now):
            return False
        changed_any = False
        for name, text in now.items():
            if text == locked[name]:
                continue
            before_shared, before = suite_parts.read(locked[name])
            after_shared, after = suite_parts.read(text)
            if before_shared != after_shared or set(before) != set(after):
                return False
            for title, block in after.items():
                if block == before[title]:
                    continue
                if not any(title == test or title in test or test in title for test in under_repair):
                    return False
                had, has = _assertions_in(before[title]), _assertions_in(block)
                if has < 1 or has < had * LEAST_ASSERTIONS_KEPT:
                    return False
                changed_any = True
        return changed_any
    except Exception:  # noqa: BLE001 - then the review reads it whole, as before
        return False


class _TargetedSuiteRepair:
    """`TARGETED_SUITE_REPAIR` as the switch registry reads one: off in code, the compose file turns it on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A reopened suite whose repair changed only the tests sent for repair - each still tagged and still "
                   "asserting - is locked again on the harness's checks, without a second full review. Measured on one "
                   "run, that review raised four new findings and re-locking took fourteen minutes.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("TARGETED_SUITE_REPAIR", _TargetedSuiteRepair.ON_BY_DEFAULT)


targeted_repair_switch = _TargetedSuiteRepair()


def _the_files_of(directory: Path) -> dict[str, str]:
    """{path relative to `directory`: text} for every file under it; {} if there is none."""
    if not directory.is_dir():
        return {}
    return {
        path.relative_to(directory).as_posix(): path.read_text(encoding="utf-8", errors="replace")
        for path in sorted(directory.rglob("*")) if path.is_file()
    }


def _keep_this_version(root: Path, snapshot: Path, before: dict[str, str]) -> int:
    """Copy the snapshot just taken to the next version, with its diff from `before`. Never raises."""
    import difflib

    try:
        versions = root / LOCKS_DIR
        number = 1 + max(
            (int(path.name[1:]) for path in versions.glob("v*") if path.is_dir() and path.name[1:].isdigit()),
            default=0,
        )
        shutil.copytree(snapshot, versions / f"v{number}")
        if number > 1:
            after = _the_files_of(snapshot)
            diff = "".join(
                line
                for name in sorted(set(before) | set(after))
                for line in difflib.unified_diff(
                    before.get(name, "").splitlines(keepends=True),
                    after.get(name, "").splitlines(keepends=True),
                    fromfile=f"v{number - 1}/{name}", tofile=f"v{number}/{name}",
                )
            )
            (versions / f"v{number}.diff").write_text(diff, encoding="utf-8")
        return number
    except Exception:  # noqa: BLE001 - the lock stands without its history
        return 0


def changes_at_this_lock(repo_root: str | Path) -> str:
    """What the version locked last changed from the one before: a count and the diff; "" for the first."""
    number = int(_state(repo_root).get("lock_version") or 0)
    path = Path(repo_root) / LOCKS_DIR / f"v{number}.diff"
    if number < 2 or not path.is_file():
        return ""
    diff = path.read_text(encoding="utf-8", errors="replace")
    added = sum(1 for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++"))
    removed = sum(1 for line in diff.splitlines() if line.startswith("-") and not line.startswith("---"))
    if not diff.strip():
        return f"Locked as version {number}, unchanged from version {number - 1}."
    return (
        f"Locked as version {number}: {added} line(s) added and {removed} removed since version "
        f"{number - 1} ({LOCKS_DIR}/v{number}.diff).\n{diff}"
    )


def unlock(repo_root: str | Path) -> None:
    """Open the suite for its QA stage. The snapshot stays until the next lock."""
    state = _state(repo_root)
    if state.pop("lock", None) is not None:
        _save_state(repo_root, state)


def is_locked(repo_root: str | Path) -> bool:
    return "lock" in _state(repo_root)


def is_being_repaired(repo_root: str | Path) -> bool:
    """Whether a suite locked before is open for repair: a product has been measured against it."""
    state = _state(repo_root)
    return "lock" not in state and bool(state.get("repairing"))


def is_protected(repo_root: str | Path, relative_path: str) -> bool:
    """Whether a workspace-relative path is inside the locked suite."""
    if not is_locked(repo_root):
        return False
    where = relative_directory(repo_root)
    if not where:
        return False
    path = relative_path.strip().lstrip("/").replace("\\", "/")
    return path == where or path.startswith(where + "/")


def restore(repo_root: str | Path) -> list[str]:
    """Put the locked suite back as it was locked. One line per repair."""
    state = _state(repo_root)
    checksums: dict[str, str] = state.get("lock") or {}
    if not checksums:
        return []
    root = Path(repo_root)
    snapshot = root / SNAPSHOT_DIR
    repairs: list[str] = []
    # A suite locked before its report was left out of it still lists it.
    report = _the_report(repo_root)
    for relative, wanted in checksums.items():
        target = root / relative
        source = snapshot / relative
        if target == report or (target.is_file() and _digest(target) == wanted):
            continue
        if not source.is_file():
            continue
        existed = target.exists()
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        repairs.append(f"{relative} was {'changed' if existed else 'removed'}; the locked version is back.")
    for path in suite_files(repo_root):
        relative = path.relative_to(root).as_posix()
        if relative not in checksums:
            path.unlink(missing_ok=True)
            repairs.append(f"{relative} was added to the locked suite and has been removed.")
    if repairs:
        logger.warning("Acceptance suite restored: %s", "; ".join(repairs))
    return repairs


# --- running it -------------------------------------------------------------

#: How many failed tests of one criterion a summary lists before it counts the rest.
FAILURES_LISTED_PER_CRITERION = 20


@dataclass
class CriterionResult:
    id: str
    text: str
    status: str  # passed | failed | untested | deferred
    tests: list[dict[str, str]] = field(default_factory=list)


@dataclass
class AcceptanceResult:
    ran: bool
    exit_code: int = 1
    command: str = ""
    report: junit.Report = field(default_factory=junit.Report)
    criteria: dict[str, CriterionResult] = field(default_factory=dict)
    change_requests: dict[str, CriterionResult] = field(default_factory=dict)
    output: str = ""
    #: The errors the product's server logged while the suite ran, from the whole output (`what_the_server_logged`).
    server_log: str = ""
    repairs: list[str] = field(default_factory=list)
    problem: str = ""
    #: What the product itself reported going wrong while the suite ran - a
    #: page's uncaught errors - from the pack's `runtime_report`.
    runtime_problems: list[str] = field(default_factory=list)
    #: What the product shows a person before any test touches it (a page's
    #: accessibility tree), from the same report; "" when not recorded.
    shows: str = ""
    #: How many pixels wider than a phone's screen (375px) the page is, from
    #: the same report; 0 when it fits or was not measured.
    phone_overflow: int = 0
    #: At a phone's width: controls drawn over each other, and ones under 24x24px (Initiative B).
    overlaps: list[str] = field(default_factory=list)
    small_targets: list[str] = field(default_factory=list)
    #: Controls whose inner part (a count, an icon) does nothing when pressed, though the control acts (LF.1690).
    inert_parts: list[str] = field(default_factory=list)
    #: The serious and critical rules an accessibility engine found broken on
    #: the page as it loads - id, impact, help, count, where - from the same
    #: report; [] when none, or when it could not run.
    accessibility: list[dict[str, Any]] = field(default_factory=list)
    #: Why the harness could not measure the product at all - its own refusal, a registry it could not resolve
    #: (`unmeasured.why`); "" when it measured. Such a result is neither judged nor saved (A1).
    unmeasured: str = ""

    def failing(self, ids: Sequence[str] | None = None) -> list[CriterionResult]:
        wanted = set(ids) if ids is not None else None
        return [
            result for result in [*self.criteria.values(), *self.change_requests.values()]
            if result.status in {"failed", "untested"} and (wanted is None or result.id in wanted)
        ]

    def passing_ids(self) -> set[str]:
        return {
            result.id for result in [*self.criteria.values(), *self.change_requests.values()]
            if result.status == "passed"
        }

    def summary(self, ids: Sequence[str] | None = None, *, under_failures: dict[str, str] | None = None) -> str:
        """A table of criteria and their status, for briefs and reviews.

        `under_failures` maps a criterion id to a line said under each of its failed tests (LF.1532: in the QA lead's
        review, the failures of a sprint not built yet are named as expected).
        """
        if not self.ran:
            return f"The acceptance suite did not run: {self.problem or 'no report was written.'}"
        rows = []
        wanted = set(ids) if ids is not None else None
        for result in [*self.criteria.values(), *self.change_requests.values()]:
            if wanted is not None and result.id not in wanted:
                continue
            line = f"- {result.id} {result.status.upper()}: {result.text}"
            failed = [test for test in result.tests if test.get("outcome") == "failed"]
            # A suite parametrized over a whole input range failed 8,077 tests at once; listing each one made the QA
            # lead's request 303,776 tokens against a 170,000 context and the run failed. The first ones show the way
            # it fails; the rest are counted.
            for test in failed[:FAILURES_LISTED_PER_CRITERION]:
                # The error and the values it got, past the runner's heading for the test (LF.1393).
                line += f"\n    failed: {test.get('name')} - {what_it_said(test.get('message', ''))}"
                if said := (under_failures or {}).get(result.id):
                    line += f"\n      {said}"
                page = page_it_failed_on(test.get("message", ""))
                if page:
                    line += "\n    the page when it failed:\n" + "\n".join(
                        f"      {row}" for row in page.splitlines()
                    )
            if (more := len(failed) - FAILURES_LISTED_PER_CRITERION) > 0:
                line += f"\n    and {more} more failed tests of {result.id}, not listed here"
            rows.append(line)
        head = (
            f"Acceptance suite (`{self.command}`): {self.report.passed} passed, "
            f"{self.report.failed} failed, {self.report.skipped} skipped."
        )
        return head + self.runtime_note() + ("\n" + "\n".join(rows) if rows else "")

    def runtime_note(self) -> str:
        """What the product reported and showed by itself, before any test touched it, or ""."""
        note = ""
        if self.runtime_problems:
            note += (
                "\nBefore any test touched it, the product itself reported (fix these first: code "
                "that throws while the product loads stops everything after it, and the tests then "
                "fail for no reason of their own):\n"
                + "\n".join(f"  - {problem}" for problem in self.runtime_problems)
            )
        if self.shows and self.report.failed:
            note += (
                "\nWhat the product shows when it loads, before any test touches it - the tree the "
                "tests' locators search, so a control a test cannot find is absent here or named "
                "differently here:\n" + self.shows
            )
        return note

    def as_dict(self) -> dict[str, Any]:
        return {
            "ran": self.ran,
            "exit_code": self.exit_code,
            "command": self.command,
            "passed": self.report.passed,
            "failed": self.report.failed,
            "skipped": self.report.skipped,
            "criteria": {k: vars(v) for k, v in self.criteria.items()},
            "change_requests": {k: vars(v) for k, v in self.change_requests.items()},
            "repairs": self.repairs,
            "problem": self.problem,
            # What the runner said: a problem that reads "its output is below"
            # was saved with no output, and its cause had to be found by
            # running the command again by hand.
            "output": self.output,
            "server_log": self.server_log,
            "runtime_problems": self.runtime_problems,
            "shows": self.shows,
            "phone_overflow": self.phone_overflow,
            "overlaps": self.overlaps,
            "small_targets": self.small_targets,
            "inert_parts": self.inert_parts,
            "accessibility": self.accessibility,
            "unmeasured": self.unmeasured,
        }


def _command(repo_root: str | Path) -> tuple[list[str], str, str] | None:
    """(argv, report path relative to the project, project) for this run's suite."""
    found = contract.the_pack(repo_root)
    if found is not None and contract.runs_the_suite(*found):
        pack, record = found
        return list(record.get("acceptance_test") or pack.acceptance_test), pack.acceptance_report, str(record.get("project"))
    suite_dir = directory(repo_root)
    where = location(repo_root)
    if suite_dir is None or where is None:
        return None
    try:
        declared = json.loads((suite_dir / DECLARED_COMMAND_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    runs = _the_runs(declared)
    if runs:
        return runs[0][0], runs[0][1], where[0]
    argv = declared.get("command") if isinstance(declared, dict) else None
    report = declared.get("report") if isinstance(declared, dict) else None
    if not (isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv) and isinstance(report, str)):
        return None
    return argv, report, where[0]


#: The shape a suite's own declaration of how it runs must have.
_THE_DECLARED_SHAPE = '{"command": ["<executable>", "<argument>", ...], "report": "<file>"}'
_SEVERAL_RUNNERS = (
    'when the suite needs several runners, list each with its own report under `runs`: {"runs": [{"command": [...], '
    '"report": "<file>"}, ...]}; each runs in turn and the harness reads each report as it finishes'
)


def _the_runs(declared: Any) -> list[tuple[list[str], str]]:
    """The (argv, report) of each runner a `run.json` lists under `runs`; [] when it lists none or any is unusable."""
    listed = declared.get("runs") if isinstance(declared, dict) else None
    if not isinstance(listed, list):
        return []
    runs: list[tuple[list[str], str]] = []
    for item in listed:
        argv = item.get("command") if isinstance(item, dict) else None
        report = item.get("report") if isinstance(item, dict) else None
        if not (isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv)):
            return []
        if not isinstance(report, str) or not report.strip() or report.rstrip().endswith("/"):
            return []
        runs.append((argv, report))
    return runs


def _what_the_declaration_gets_wrong(declared: Any) -> str:
    """What makes a parsed `run.json` unusable, naming the shape; "" when nothing does."""
    if not isinstance(declared, dict):
        return f"must be one JSON object, {_THE_DECLARED_SHAPE}"
    if "runs" in declared:
        return "" if _the_runs(declared) else (
            "`runs` must list at least one runner, each with a `command` as a list of strings and a `report` file: "
            + _SEVERAL_RUNNERS)
    wrong: list[str] = []
    argv = declared.get("command")
    if not (isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv)):
        wrong.append(
            "`command` must be one command as a list of strings"
            + (f" - not a `commands` list: {_SEVERAL_RUNNERS}" if "commands" in declared else "")
        )
    report = declared.get("report")
    if not isinstance(report, str) or not report.strip() or report.rstrip().endswith("/"):
        wrong.append("`report` must be the path of one JUnit XML file the command writes, relative to the project")
    return ("; ".join(wrong) + f". The shape is {_THE_DECLARED_SHAPE}") if wrong else ""


def problems_with_the_declared_command(text: str) -> str:
    """What makes a `run.json` about to be written unusable; "" if nothing. Checked as it is written."""
    try:
        declared = json.loads(text)
    except ValueError as error:
        return f"it is not valid JSON ({error}); it must be {_THE_DECLARED_SHAPE}"
    return _what_the_declaration_gets_wrong(declared)


def _why_no_command(repo_root: str | Path) -> str:
    """Why no command is known for this suite, naming what to change; never raises.

    "no command is known for this suite" was the whole of it. Measured on one
    run whose setup was left to the agents: the suite's `run.json` held a
    `commands` list of two runners and a report directory, and QA was sent back
    twice with that sentence and nothing it could act on.
    """
    base = "no command is known for this suite"
    try:
        suite_dir = directory(repo_root)
        if suite_dir is None or location(repo_root) is None:
            return base + ": no acceptance directory is set up for it yet"
        where = suite_dir / DECLARED_COMMAND_FILE
        shown = where.relative_to(Path(repo_root)).as_posix()
        if not where.is_file():
            return f"{base}: `{shown}` is not written; it says how the suite runs, as {_THE_DECLARED_SHAPE}"
        try:
            declared = json.loads(where.read_text(encoding="utf-8"))
        except ValueError as error:
            return f"{base}: `{shown}` is not valid JSON ({error}); it must be {_THE_DECLARED_SHAPE}"
        wrong = _what_the_declaration_gets_wrong(declared)
        if wrong:
            return f"{base}: `{shown}` {wrong}"
    except Exception:  # noqa: BLE001 - the short answer is still an answer
        return base
    return base


def _sandbox_runner(repo_root: str | Path) -> Runner:
    from app.stacks.scaffold import sandbox_runner

    return sandbox_runner(repo_root)


#: How a suite runner marks what the product's server printed: Playwright's `webServer` prefix.
_A_SERVER_LINE = re.compile(r"^\[WebServer\] ?(.*)$")
#: Lines of the server's log a defect carries, at most.
MOST_SERVER_LINES = 12


def what_the_server_logged(output: str) -> str:
    """The errors the product's server logged while the suite ran, with their frames in the product's own files; "".

    Measured on one run: `POST /notes` answered 500 and the server logged `Error: Internal server error at
    NotesRepository.save (src/services/persistence.ts:44)` under Playwright's `[WebServer]` prefix; no fixer was
    shown it, and five in a row changed nothing or chased the tests. Read by `what_went_wrong.the_errors_logged`, the
    one reader of a server's errors: measured on two medium runs, access lines (`"POST /api/register HTTP/1.1" 500
    Internal Server Error`) were kept as errors, twelve of them filled the room, and the traceback behind them -
    `no such table: users` - was dropped (LF.1410).
    """
    from app.acceptance.what_went_wrong import the_errors_logged

    lines = [match.group(1) for line in str(output or "").splitlines()
             if (match := _A_SERVER_LINE.match(line.strip())) is not None]
    kept = the_errors_logged(lines, most_lines=MOST_SERVER_LINES, most_characters=1_500)
    return "\n".join(part for part in ("\n".join(kept), what_a_stopped_service_wrote(output)) if part)


#: The most of a stopped service's report a defect carries: its own 2,000 characters of output and the line before them.
STOPPED_SERVICE_CHARS = 2_200


def what_a_stopped_service_wrote(output: str) -> str:
    """The restart helper's last report of a service that stopped by itself under a test, with what it wrote; "".

    Measured on one run: a test saw only a closed connection and the report sat in the suite's output, which no fixer is
    shown, while the service's own fatal error named the cause.
    """
    from app.stacks.packs._service import SERVICE_STOPPED_BY_ITSELF  # noqa: PLC0415 - a pack's text, read here alone

    text = str(output or "")
    at = text.rfind(SERVICE_STOPPED_BY_ITSELF)
    return text[at:at + STOPPED_SERVICE_CHARS].strip() if at >= 0 else ""


#: Folders whose XML is no suite's report.
_NOT_THE_SUITE_S = NOT_THE_PRODUCT


#: A runner's own count of what it ran: `5 failed`, `2 passed`, `12 tests`.
_TESTS_COUNTED = re.compile(r"\b\d+\s+(?:passed|failed|tests?)\b", re.I)


#: The sandbox's exit status for a command it ended at its time limit.
_TIME_LIMIT_EXIT = 124


def _ended_at_the_limit(report_path: str) -> str:
    """Why a run ended at its time limit left no report.

    Measured on one run: a suite written before its product waited out every test's own limit and was ended at the
    command's; its writer was told the report setting was at fault.
    """
    return (
        f"the run was ended at its time limit, so the runner never wrote its report at `{report_path}`. The report "
        "setting is not at fault: shorten how long a failing test waits (the time limit of each test and of each "
        "expectation in it), so that the whole suite ends within the command's limit even when every test fails; "
        "its output is below"
    )


def _ended_at_its_limit(code: int, outcome: Any) -> bool:
    """Whether the run was ended at its time limit: the time-out exit status, or - in a sealed command container,
    which answers a run it ended with no exit status at all - the sandbox's time-out error."""
    from app.tools.sandbox import held_to_its_time_limit  # noqa: PLC0415 - the sandbox's own reading of its answer

    return code == _TIME_LIMIT_EXIT or held_to_its_time_limit(outcome)


def _no_report(project_dir: Path, report_path: str, started: float, command: str = "", output: str = "") -> str:
    """Why a run left no report: where it was looked for and the JUnit files this run did write.

    Measured on one run: the browser runner ran every test and printed its counts, but its command asked for the report
    in a form the runner does not read; five rounds were told only where the report was missing, and the run failed.
    """
    written: list[str] = []
    if project_dir.is_dir():
        for found in sorted(project_dir.rglob("*.xml")):
            try:
                relative = found.relative_to(project_dir)
                if _NOT_THE_SUITE_S & set(relative.parts) or found.stat().st_mtime < started:
                    continue
                if junit.read(found).tests:
                    written.append(f"`{relative.as_posix()}`")
            except OSError:
                continue
    problem = f"the runner wrote no report at `{report_path}`, relative to the project, which is where `report` says it is"
    if written:
        problem += f". This run did write {', '.join(written[:5])}"
    # Named first and alone: inside the paragraph about every runner, five rounds read past it and the run failed.
    for file, wrong, right in test_runners.settings_not_read(command.split(), project_dir):
        problem += (
            f". `{file}` sets `{wrong}`, which it does not read: it reads `{right}`, so what was set there is ignored. "
            f"Rename `{wrong}` to `{right}`"
        )
    if command and _TESTS_COUNTED.search(_AN_ANSI_COLOUR.sub("", output or "")):
        from app.plugins.seed import JUNIT_REPORTS  # noqa: PLC0415 - the runners' own forms are the seed's to know

        problem += (
            f". `{command}` ran its tests - its output counts them - and still wrote nothing there, so the fault is how "
            f"that command asks for its report, not the tests. {JUNIT_REPORTS}"
        )
    return (
        problem + f". A runner that empties its output folder deletes a report another runner left there: {_SEVERAL_RUNNERS}; "
        "its output is below"
    )


def _declared_runs(repo_root: str | Path) -> list[tuple[list[str], str]]:
    """The runners this suite's `run.json` lists, when it lists more than one and no pack decides; else []."""
    suite_dir = directory(repo_root)
    found = contract.the_pack(repo_root)
    if suite_dir is None or (found is not None and contract.runs_the_suite(*found)):
        return []
    try:
        runs = _the_runs(json.loads((suite_dir / DECLARED_COMMAND_FILE).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return []
    return runs if len(runs) > 1 else []


def _run_each(
    runs: list[tuple[list[str], str]], run_one: Runner, project: str, project_dir: Path,
) -> tuple[dict[str, Any], str]:
    """Run each runner, reading its report as it finishes: a later runner may empty the folder it sits in.

    Every test goes into the first runner's report, which is what the rest of the harness reads. Returns the combined
    outcome and the report no run wrote, or "" when each wrote its own.
    """
    code, said, suites, missing = 0, [], [], ""
    for argv, report_path in runs:
        report_file = project_dir / report_path
        junit.clear(report_file)
        outcome = run_one(argv, "test", project)
        try:
            code = max(code, int(str(outcome.get("returncode", "1")).strip() or 1))
        except ValueError:
            code = max(code, 1)
        said.extend(str(outcome.get(k)) for k in ("error", "stdout", "stderr") if outcome.get(k))
        try:
            root = ET.fromstring(report_file.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ET.ParseError):
            missing = missing or report_path
            continue
        suites.extend(list(root) if root.tag == "testsuites" else [root])
    first = project_dir / runs[0][1]
    junit.clear(first)
    if not missing:
        whole = ET.Element("testsuites")
        whole.extend(suites)
        first.parent.mkdir(parents=True, exist_ok=True)
        first.write_bytes(ET.tostring(whole, encoding="utf-8"))
    return {"returncode": str(code), "stdout": "\n".join(said)}, missing


def _the_due_selection(repo_root: str | Path, argv: Sequence[str]) -> tuple[list[str], Any]:
    """(the command a run takes, the `due_tests.Selection` it asks for); (argv, None) for the whole suite, as always.

    The pack's runner is asked for the tests the recorded sprint scope makes due (`due_tests.choose`); a pack that
    cannot ask, a suite without a pack, or anything unreadable runs the whole suite.
    """
    from app.acceptance import due_tests, sprint_scope

    try:
        found = contract.the_pack(repo_root)
        select = getattr(found[0], "acceptance_selection", None) if found else None
        where = location(repo_root)
        if select is None or where is None:
            return list(argv), None
        project = (Path(repo_root) / where[0]).resolve()
        tests: list[tuple[str, tuple[str, ...]]] = []
        for file, name in declared_tests(repo_root):
            path = (Path(repo_root) / file).resolve()
            shown = path.relative_to(project).as_posix() if path.is_relative_to(project) else file
            tests.append((shown, junit.tags_in(name)))
        chosen = due_tests.choose(
            not_yet_due=sprint_scope.not_yet_due(repo_root), sprints=sprint_scope.sprints(repo_root), tests=tests)
        selected = select(tuple(argv), chosen.due, chosen.files) if chosen is not None else None
    except Exception:  # noqa: BLE001 - the whole suite, as before
        logger.debug("Could not choose the due tests", exc_info=True)
        return list(argv), None
    return (list(selected), chosen) if selected else (list(argv), None)


def _the_selection_fell_short(repo_root: str | Path, report: junit.Report, chosen: Any, output: str) -> bool:
    """Whether a run asked for the due tests left one out, so the whole suite must run; never for a product that did
    not start, which the whole suite would only find again."""
    from app.acceptance import due_tests

    if not report.tests and the_product_did_not_start(output, repo_root):
        return False
    return not due_tests.held(report, chosen, coverage(repo_root))


def run(repo_root: str | Path, *, runner: Runner | None = None, save: bool = True) -> AcceptanceResult:
    """Run the suite the way the harness always does, and read what it proved.

    A run the harness could not take (`AcceptanceResult.unmeasured`) is tried once more after a short wait; still not
    taken, it is recorded for the operator, and the last measurement stands: it is not saved over it (A1).
    """
    from app.acceptance import unmeasured
    from app.observability import harness_steps

    # Its whole span, with what it found, in the run's transcript (LF.1670).
    with harness_steps.step("acceptance run") as said:
        result = unmeasured.once_more(lambda: _run_once(repo_root, runner, save), lambda measured: measured.unmeasured)
        said.update(ran=bool(result.ran), exit=result.exit_code, criteria_failing=len(result.failing()),
                    **({"unmeasured": str(result.unmeasured)[:200]} if result.unmeasured else {}))
    if save:
        if result.unmeasured:
            unmeasured.record(repo_root, "acceptance suite", result.unmeasured)
        else:
            unmeasured.taken(repo_root)
    return result


def _run_once(repo_root: str | Path, runner: Runner | None, save: bool) -> AcceptanceResult:
    repairs = restore(repo_root)
    try:
        repairs += contract.enforce(repo_root)
    except Exception:  # noqa: BLE001 - a repair that fails leaves the run as it was
        logger.debug("Could not enforce the project contract", exc_info=True)
    # Kept with the run's repairs: an install that failed is why nothing it
    # declares is there, and the round raises it (`acceptance_nodes`).
    repairs += contract.install_if_the_manifests_changed(repo_root, runner)
    command = _command(repo_root)
    if command is None:
        result = AcceptanceResult(ran=False, repairs=repairs, problem=_why_no_command(repo_root))
        return _judged(repo_root, result, save)
    argv, report_path, project = command
    # While a sprint is built, only its due tests run, earliest sprint's files first (LF.1265, `due_tests`).
    whole, (argv, chosen) = list(argv), _the_due_selection(repo_root, argv)
    report_file = Path(repo_root) / project / report_path
    several = _declared_runs(repo_root)
    shown = " && ".join(" ".join(each) for each, _ in several) or " ".join(argv)
    if not repairs:
        # Nothing was put back or installed, and the product is as it was when last measured: that run stands (MEASURE_ONCE).
        from app.acceptance.measured_once import saved_run_if_unchanged

        kept = saved_run_if_unchanged(repo_root, shown, report_file)
        if kept is not None:
            if save:
                # The product's own start is asked of a reused measurement too. Measured on one run: the setup wrote
                # the whole product, nothing changed after the lock, and every later measurement - the release's
                # included - reused the one taken just before the lock, when this check does not run; `start.sh`
                # ran a bare `python3` without the framework, and the product scored 0 of 9 with 33 of 33 locked.
                _the_product_s_own_start(repo_root, kept)
            return _judged(repo_root, kept, save)
    junit.clear(report_file)
    runtime_file = _runtime_report(repo_root, project)
    if runtime_file is not None:
        runtime_file.unlink(missing_ok=True)
    started = time.time() - 1
    run_one = runner or _sandbox_runner(repo_root)
    unwritten_by = " ".join(argv)
    if several:
        outcome, unwritten = _run_each(several, run_one, project, Path(repo_root) / project)
        report_path = unwritten or report_path
        unwritten_by = next((" ".join(each) for each, report in several if report == unwritten), unwritten_by)
    else:
        outcome = run_one(argv, "test", project)
    try:
        code = int(str(outcome.get("returncode", "1")).strip() or 1)
    except ValueError:
        code = 1
    output = "\n".join(str(outcome.get(k) or "") for k in ("error", "stdout", "stderr") if outcome.get(k))
    report = junit.read(report_file)
    if chosen is not None and _the_selection_fell_short(repo_root, report, chosen, output):
        logger.warning("The run of the due tests reported fewer than were due; the whole suite is run instead")
        junit.clear(report_file)
        outcome = run_one(whole, "test", project)
        try:
            code = int(str(outcome.get("returncode", "1")).strip() or 1)
        except ValueError:
            code = 1
        output = "\n".join(str(outcome.get(k) or "") for k in ("error", "stdout", "stderr") if outcome.get(k))
        report, shown = junit.read(report_file), " ".join(whole)
    from app.acceptance import due_tests, sprint_scope

    # A runner that cannot be asked for the due tests ran a later sprint's too: they are not counted, nor shown.
    report = due_tests.without_the_not_yet_due(report, sprint_scope.not_yet_due(repo_root))
    result = AcceptanceResult(
        ran=report.found,
        exit_code=code,
        command=shown,
        report=report,
        output=output[-OUTPUT_TAIL_CHARS:],
        server_log=what_the_server_logged(output),
        repairs=repairs,
        problem="" if report.found else _ended_at_the_limit(report_path) if _ended_at_its_limit(code, outcome) else _no_report(
            Path(repo_root) / project, report_path, started, unwritten_by, output
        ),
    )
    from app.acceptance import unmeasured

    result.unmeasured = unmeasured.why(outcome, reached_tests=bool(report.tests)) or unmeasured.in_the_repairs(repairs)
    if result.unmeasured:
        # Nothing about the product was learnt: no criterion is judged failing on it, and nothing is saved over the
        # last measurement. Measured: a memory refusal failed every criterion of a round and a sprint was re-planned.
        result.ran = False
        result.problem = f"The harness could not measure the product: {result.unmeasured}"
        return result
    if not report.tests:
        # No test ran because the product never started: the suite is not at
        # fault, and the product's own error is the defect (`the_product_did_not_start`).
        never_started = the_product_did_not_start(output, repo_root)
        if never_started:
            result.problem = never_started
    else:
        # Every test ran and each that failed did so because the service it
        # starts never came up: the same one cause (`every_failure_is_the_start`).
        never_started = every_failure_is_the_start(report, repo_root)
        if never_started:
            result.problem = never_started
        else:
            crashed = the_product_crashed_mid_suite(report, output)
            if crashed:
                result.problem = crashed
    result.runtime_problems, result.shows = _read_runtime_report(runtime_file)
    result.phone_overflow = _read_phone_overflow(runtime_file)
    result.overlaps, result.small_targets = _read_layout_findings(runtime_file)
    result.inert_parts = _read_inert_parts(runtime_file)
    result.accessibility = _read_accessibility(runtime_file)
    _with_what_may_hide_it(result)
    _with_the_pages_they_failed_on(repo_root, project, result)
    _with_the_errors_the_service_logged(repo_root, project, result)
    # A measurement the run keeps, not a probe's run on a product broken on purpose.
    if save:
        from app.acceptance import start_output

        start_output.add_to(repo_root, result)
        _the_product_s_own_start(repo_root, result)
    return _judged(repo_root, result, save)


def _the_product_s_own_start(repo_root: str | Path, result: AcceptanceResult) -> None:
    """A green locked suite whose product's own start command fails is a product that did not start.

    A suite's runner may start the product its own way. Measured on one run: `start.sh` passed the server an option it
    does not have, the suite passed 33 of 33, and no test of the benchmark's hidden suite could run.
    """
    from app.acceptance import own_start_reused, start_output

    report = result.report
    if result.problem or not report.tests or report.failed or not is_locked(repo_root):
        return

    def check() -> tuple[str, str]:
        unusable = start_output.how_it_is_used_fails(repo_root)
        return unusable, "" if unusable else start_output.what_it_wrote(repo_root)

    # On code unchanged since the last check, what it said then (`own_start_reused`, behind its switch).
    unusable, wrote = own_start_reused.checked(repo_root, check)
    if unusable:
        result.problem = f"{PRODUCT_DID_NOT_START}: {unusable}"
        return
    stopped = re.search(r"it stopped by itself with exit code (\d+)", wrote)
    if stopped and int(stopped.group(1)) != 0:
        result.problem = (
            f"{PRODUCT_DID_NOT_START} through its own start command, though the suite's way of starting it passed: "
            f"{wrote}"
        )
        result.server_log = "\n".join(part for part in (str(result.server_log or ""), wrote) if part)


#: How much of the page a failing test met is kept with it, and for how many
#: failing tests: enough to see what was there, bounded so a red suite's
#: summary stays readable.
#: The cut keeps the part around what the test looked for (`failure_page.kept`, LF.1460).
FAILURE_PAGE_CHARS = 1_500
MOST_FAILURE_PAGES = 8


#: Where a failing test's message carries the page it failed on.
_PAGE_MARK = "\nWhat the page showed when this failed:\n"


def page_it_failed_on(message: str) -> str:
    """The page a failing test met, from its message, or ""."""
    text = str(message or "")
    return text.split(_PAGE_MARK, 1)[1].strip() if _PAGE_MARK in text else ""


def _with_the_pages_they_failed_on(repo_root: str | Path, project: str, result: AcceptanceResult) -> None:
    """Add to each failing test what the product showed when it failed, where the pack can tell.

    "Element not found" cannot say whether a control is absent, misnamed, or
    never appeared after the action before it; the page at that moment does.
    Never raises.
    """
    found = contract.the_pack(repo_root)
    if found is None or found[0].failure_pages is None:
        return
    pack = found[0]
    try:
        pages = pack.failure_pages(Path(repo_root) / project, pack.evidence_dir or "test-results")
    except Exception:  # noqa: BLE001 - the failures stand without their pages
        return
    if not pages:
        return
    from app.acceptance import failure_page
    from app.acceptance.failure_said import what_it_sought
    from app.acceptance.junit import tags_in

    def page_of(test: Any) -> str:
        return (pages.get(test.name) or pages.get(test.name.split(" › ")[-1].strip()) or "") if test.outcome == "failed" else ""

    # The first failing test of each criterion first, then the rest (LF.1460).
    with_a_page = [i for i, t in enumerate(result.report.tests) if page_of(t)]
    order = failure_page.in_order([result.report.tests[i] for i in with_a_page], lambda t: tags_in(t.name))
    given = {with_a_page[i] for i in order[:MOST_FAILURE_PAGES]}
    tests = []
    for position, test in enumerate(result.report.tests):
        page = page_of(test) if position in given else ""
        if page:
            near = _a_near_miss(pack, test.message, page)
            # Cut around what the test looked for, not at its head (LF.1460).
            shown = failure_page.kept(page, what_it_sought(test.message), FAILURE_PAGE_CHARS)
            test = replace(test, message=f"{test.message}{_PAGE_MARK}{shown}{near}")
        tests.append(test)
    result.report = replace(result.report, tests=tests)


#: A browser's word that it found the element and it cannot be seen.
_FOUND_BUT_HIDDEN = re.compile(r"Received:\s*hidden|unexpected value \"hidden\"")
_WHAT_MAY_HIDE_IT = (
    "\nThe element is on the page with its text, and the browser cannot see it. When its own style hides nothing, a "
    "parent is the cause: an element with no width or height counts as hidden, and a parent in a flexible layout can "
    "shrink to nothing. Measure the width of each parent in turn, from the element up, before changing its text or style."
)


def _with_what_may_hide_it(result: AcceptanceResult) -> None:
    """Add to each failure of an element found and hidden where to look: measured, fixers read its own style for hours."""
    report = result.report
    if not any(test.outcome == "failed" and _FOUND_BUT_HIDDEN.search(test.message or "") for test in report.tests):
        return
    result.report = replace(report, tests=[
        replace(test, message=f"{test.message}{_WHAT_MAY_HIDE_IT}")
        if test.outcome == "failed" and _FOUND_BUT_HIDDEN.search(test.message or "") else test
        for test in report.tests
    ])


#: Where a pack's acceptance setup writes what the service printed while the suite ran.
SERVICE_LOG = "test-results/service.log"
MOST_SERVICE_ERRORS = 2
_A_TRACEBACK = "Traceback (most recent call last):"
_A_SERVER_ERROR = re.compile(r"\b50\d\b|Internal Server Error", re.I)
_AN_EXCEPTION_LINE = re.compile(r"^[A-Za-z_][\w.]*(?:Error|Exception|Exit|Warning)\b.*$")
_SERVICE_ERRORS_MARK = "\nThe service logged this while the suite ran:\n"
UNLOGGED_SERVER_ERROR = (
    "- nothing: the service logged no error for this server error. Something in the product answers it without "
    "logging what failed - a catch-all error handler, or a `try` that turns any exception into a 500. Make it log "
    "the exception with its traceback (or let it propagate) first: the next run of the suite then shows the cause "
    "here.\n"
)


def the_errors_a_service_logged(repo_root: str | Path, project: str) -> list[str]:
    """The last distinct errors the service logged, each as its exception line and where in the project it was raised.

    A test that meets a 500 learns only that the service failed; the traceback the service printed names the cause
    (measured: `TypeError: 'password' is an invalid keyword argument for Account`, a route and a model that disagreed
    on a field name, which fixers did not find in five rounds without it). Never raises.
    """
    try:
        text = (Path(repo_root) / project / SERVICE_LOG).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found: dict[str, str] = {}
    for block in text.split(_A_TRACEBACK)[1:]:
        lines = [line.rstrip() for line in block.splitlines()]
        exception = next((line.strip() for line in reversed(lines) if _AN_EXCEPTION_LINE.match(line.strip())), "")
        if not exception:
            continue
        frames = [line.strip() for line in lines
                  if line.strip().startswith("File ") and ".py" in line and "site-packages" not in line]
        found.pop(exception, None)
        found[exception] = f"{exception}" + (f" ({frames[-1]})" if frames else "")
    return list(found.values())[-MOST_SERVICE_ERRORS:]


def _with_the_errors_the_service_logged(repo_root: str | Path, project: str, result: AcceptanceResult) -> None:
    """Add what the service logged to each failing test that met a server error. Never raises."""
    try:
        errors = the_errors_a_service_logged(repo_root, project)
        if errors:
            added = "".join(f"- {error[:400]}\n" for error in errors)
        elif (Path(repo_root) / project / SERVICE_LOG).is_file():
            # A log was kept and holds no error: the product answered the 500 without logging what failed. Measured
            # on one run: a catch-all error handler returned a bare 500, and fixes went at sign-in blind for an hour.
            added = UNLOGGED_SERVER_ERROR
        else:
            return
        tests = [
            replace(test, message=f"{test.message}{_SERVICE_ERRORS_MARK}{added}")
            if test.outcome == "failed" and _A_SERVER_ERROR.search(test.message or "")
            and _SERVICE_ERRORS_MARK not in (test.message or "") else test
            for test in result.report.tests
        ]
        result.report = replace(result.report, tests=tests)
    except Exception:  # noqa: BLE001 - the failures stand without it
        return


def _a_near_miss(pack: Any, message: str, page: str) -> str:
    if pack.near_misses is None:
        return ""
    try:
        return pack.near_misses(message, page) or ""
    except Exception:  # noqa: BLE001 - the failure stands without the hint
        return ""


#: How many of the product's own reported problems a result keeps.
MOST_RUNTIME_PROBLEMS = 10


def _runtime_report(repo_root: str | Path, project: str) -> Path | None:
    found = contract.the_pack(repo_root)
    if found is None or not found[0].runtime_report:
        return None
    return Path(repo_root) / project / found[0].runtime_report


#: How much of what the product shows a result keeps.
MOST_SHOWN_CHARS = 1_500


def _read_runtime_report(path: Path | None) -> tuple[list[str], str]:
    """(problems, what it shows) from the pack's runtime report; a bare list is problems only."""
    if path is None:
        return [], ""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], ""
    if isinstance(data, list):
        data = {"problems": data}
    if not isinstance(data, dict):
        return [], ""
    problems = [str(item)[:400] for item in data.get("problems") or [] if str(item).strip()]
    return problems[:MOST_RUNTIME_PROBLEMS], str(data.get("shows") or "")[:MOST_SHOWN_CHARS]


def _read_phone_overflow(path: Path | None) -> int:
    """How far past a phone's width the page reached, from the pack's runtime report; 0 if unknown."""
    if path is None:
        return 0
    try:
        layout = json.loads(path.read_text(encoding="utf-8")).get("layout") or {}
        return max(0, int(layout.get("phoneOverflow") or 0))
    except (OSError, ValueError, AttributeError, TypeError):
        return 0


def _read_layout_findings(path: Path | None) -> tuple[list[str], list[str]]:
    """(controls drawn over each other, controls too small to tap) at a phone's width, from the runtime report."""
    if path is None:
        return [], []
    try:
        layout = json.loads(path.read_text(encoding="utf-8")).get("layout") or {}
    except (OSError, ValueError, AttributeError):
        return [], []

    def kept(key: str) -> list[str]:
        found = layout.get(key) if isinstance(layout, dict) else None
        return [str(item)[:160] for item in (found if isinstance(found, list) else [])[:5]]

    return kept("overlaps"), kept("smallTargets")


def _read_inert_parts(path: Path | None) -> list[str]:
    """The controls whose inner part does nothing when pressed, from the page check's report (`INERT_PARTS`)."""
    if path is None:
        return []
    try:
        found = (json.loads(path.read_text(encoding="utf-8")).get("layout") or {}).get("inertParts")
    except (OSError, ValueError, AttributeError):
        return []
    return [str(item)[:200] for item in (found if isinstance(found, list) else [])[:3] if str(item).strip()]


def _read_accessibility(path: Path | None) -> list[dict[str, Any]]:
    """The accessibility rules the page probe found broken, from its report; [] if none or unknown."""
    if path is None:
        return []
    try:
        found = json.loads(path.read_text(encoding="utf-8")).get("layout", {}).get("accessibility") or []
    except (OSError, ValueError, AttributeError):
        return []
    kept = []
    for rule in found if isinstance(found, list) else []:
        if isinstance(rule, dict) and rule.get("id"):
            kept.append({
                "id": str(rule.get("id"))[:80],
                "impact": str(rule.get("impact") or "")[:20],
                "help": str(rule.get("help") or "")[:200],
                "count": int(rule.get("count") or 0) if str(rule.get("count") or "0").isdigit() else 0,
                "where": [str(item)[:120] for item in (rule.get("where") or [])[:3]],
                "why": [str(item)[:240] for item in (rule.get("why") or [])[:3]],
            })
    return kept[:10]


#: The status of a criterion a later sprint delivers: not run, not failing, not untested.
NOT_YET_DUE = "not_yet_due"


def _judged(repo_root: str | Path, result: AcceptanceResult, save: bool) -> AcceptanceResult:
    excused = deferred(repo_root)
    by_tag: dict[str, list[junit.TestResult]] = {}
    for test in result.report.tests:
        for tag in test.tags:
            by_tag.setdefault(tag, []).append(test)
    # A criterion due now is judged by its tests that can pass now: one that
    # also needs a later sprint's work fails until then, whatever it carries.
    # See `sprint_scope.waiting_tests`. A criterion with no other test keeps
    # them all, as before.
    from app.acceptance import earlier_tests, sprint_scope

    # A criterion this run has tests for is judged by them, not by a test the product came with that carries the same
    # number of an earlier brief (M2.26).
    earlier = earlier_tests.names(repo_root)
    for tag, tests in by_tag.items() if earlier else ():
        by_tag[tag] = [t for t in tests if not earlier_tests.is_one(t.name, earlier)] or tests
    waiting = sprint_scope.waiting_tests(repo_root)
    # A criterion a later sprint delivers is neither failing nor untested: its tests are not run until then (LF.1265).
    later = set(sprint_scope.not_yet_due(repo_root))
    # A criterion about the suite itself is judged by this run of it, whatever a test of it that starts the suite
    # again says (LF.2484).
    from app.acceptance import about_the_suite

    own_runs = about_the_suite.tests_that_run_their_own_suite(repo_root)
    finished = [test.outcome for test in result.report.tests if test.outcome in ("passed", "failed")]

    def judge(item_id: str, text: str) -> CriterionResult:
        tests = by_tag.get(item_id, [])
        if item_id not in excused and item_id not in later and all(
                any(name in test.name for name in own_runs) for test in tests) and (
                shown := about_the_suite.proof(text, finished.count("passed"), finished.count("failed"),
                                               result.exit_code)):
            return CriterionResult(id=item_id, text=text, status="passed", tests=[shown])
        # A criterion about the whole interface whose every test needs a later sprint's work is not due yet
        # (`CROSS_CUTTING_CRITERIA_BY_SPRINT`): it is due a sprint at a time, for what each sprint has built.
        not_built_yet = False
        if waiting:
            can_pass_now = [t for t in tests if not sprint_scope.waits_on(t.name, waiting)]
            not_built_yet = bool(tests) and not can_pass_now and sprint_scope.due_a_sprint_at_a_time(
                repo_root, item_id, text)
            tests = can_pass_now or tests
        if item_id in excused:
            status = "deferred"
        elif item_id in later or not_built_yet:
            status = NOT_YET_DUE
        elif not tests:
            status = "untested"
        elif any(t.outcome == "failed" for t in tests) or all(t.outcome == "skipped" for t in tests):
            status = "failed"
        else:
            status = "passed"
        return CriterionResult(
            id=item_id, text=text, status=status,
            tests=[{"name": t.name, "outcome": t.outcome, "message": t.message,
                    # Where it lives, when another test of the run has its name (LF.2576).
                    **({"file": t.file or t.suite or t.within} if named.count(t.name) > 1 else {})} for t in tests],
        )

    named = [test.name for test in result.report.tests]
    for criterion in criteria(repo_root):
        result.criteria[criterion.id] = judge(criterion.id, criterion.text)
    for change_id, text in (_state(repo_root).get("change_requests") or {}).items():
        result.change_requests[change_id] = judge(change_id, str(text))
    if save:
        product = _keep_the_result(repo_root, result)
        if product is not None:
            from app.acceptance import seen_both_ways

            seen_both_ways.noted(repo_root, result.report.tests, product)  # a test that passed and failed on it (M2.53)
            try:
                _keep_in_the_history(repo_root, result, product)
            except OSError:
                logger.debug("Could not keep the acceptance result in the history", exc_info=True)
    return result


def _keep_the_result(repo_root: str | Path, result: AcceptanceResult) -> str | None:
    """Save `result` as the last run of the suite, with the product it measured; that product, or None when not saved."""
    try:
        path = Path(repo_root) / RESULT_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        saved = result.as_dict()
        from app.acceptance import earlier_tests

        if earlier := earlier_tests.outcomes(repo_root, result.report.tests):
            saved["earlier"] = earlier  # what a part of a brief built in parts goes on by (LF.2591)
        # The product this measured, so a later probe can tell "unchanged" (`unstable`).
        from app.acceptance.unstable import fingerprint

        saved["fingerprint"] = fingerprint(repo_root)
        path.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
        return saved["fingerprint"]
    except OSError:
        logger.debug("Could not save the acceptance result", exc_info=True)
        return None


def _keep_in_the_history(repo_root: str | Path, result: AcceptanceResult, product: str) -> None:
    """Add this measurement to the history; warn when the same product measured worse than it did before.

    Measured on one run: the suite passed 17 of 17, ten minutes later 3 of 17 with not a line of the product changed
    - a compiled copy of a change already undone was running - and only the latest result was kept, so nothing showed
    the fall. The same product cannot honestly measure worse: the place it runs in changed.
    """
    import datetime

    passed = sum(1 for test in result.report.tests if test.outcome == "passed")
    entry = {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "product": product, "ran": bool(result.ran), "tests": len(result.report.tests), "passed": passed,
    }
    path = Path(repo_root) / HISTORY_FILE
    earlier = [] if not path.is_file() else [
        line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    for line in reversed(earlier):
        try:
            before = json.loads(line)
        except ValueError:
            continue
        if before.get("product") == product and before.get("ran") and result.ran:
            if passed < int(before.get("passed") or 0):
                logger.warning(
                    "The same product measured worse than it did at %s: %d of %d passing, now %d of %d. Nothing in the"
                    " product changed, so what it runs on did - a stale cache, a leftover change or process.",
                    before.get("at"), before.get("passed"), before.get("tests"), passed, entry["tests"],
                )
                entry["worse_than_the_same_product_at"] = before.get("at")
            break
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


def same_product_measured_worse(repo_root: str | Path) -> list[dict[str, Any]]:
    """The history's measurements that fared worse than the same product had; [] when none."""
    path = Path(repo_root) / HISTORY_FILE
    found = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("worse_than_the_same_product_at"):
                found.append(entry)
    return found


def _source_bugs_by_suffix() -> dict[str, tuple[str, ...]]:
    """Per test-file suffix, the patterns of a test's own source that no product can pass."""
    from app.stacks.packs import _javascript

    return {suffix: _javascript.TEST_SOURCE_BUGS for suffix in (".js", ".mjs", ".cjs", ".ts", ".mts", ".tsx", ".jsx")}


_SOURCE_BUGS = _source_bugs_by_suffix()


def _nothing_from_the_product_by_suffix() -> dict[str, tuple[Callable[[str, str, str], bool],
                                                              Callable[[str], Sequence[tuple[int, str]]]]]:
    """Per test-file suffix, (whether a field read off nothing was read off the product's answer, the tests of a file
    that read the product's answer without asserting its status) - by the language's own reading of its tests."""
    from app.stacks.packs import _javascript

    readers = (_javascript.null_from_the_product, _javascript.answers_read_unchecked)
    return {suffix: readers for suffix in (".js", ".mjs", ".cjs", ".ts", ".mts", ".tsx", ".jsx")}


_NOTHING_FROM_THE_PRODUCT = _nothing_from_the_product_by_suffix()
#: Where a test's body begins in a spec file: `test('name'`, `it("name"`.
_A_TEST_STARTS = re.compile(r"^\s*(?:test|it)(?:\.\w+)?\(\s*" + suite_parts.TITLE, re.M)


def _the_tests_sources(repo_root: str | Path) -> dict[str, tuple[str, str]]:
    """Each acceptance test's own body by its name, with its file's suffix; {} when it cannot be read."""
    found: dict[str, tuple[str, str]] = {}
    try:
        for path in suite_files(repo_root):
            text = path.read_text(encoding="utf-8", errors="replace")
            starts = list(_A_TEST_STARTS.finditer(text))
            for index, match in enumerate(starts):
                end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
                found.setdefault(suite_parts.said(match.group(2)).strip(), (text[match.start():end], path.suffix.lower()))
    except Exception:  # noqa: BLE001 - the failure messages alone, as before
        return {}
    return found


def _the_tests_files(repo_root: str | Path) -> dict[str, Path]:
    """The file each acceptance test is written in, by its name; {} when it cannot be read."""
    found: dict[str, Path] = {}
    try:
        for path in suite_files(repo_root):
            for match in _A_TEST_STARTS.finditer(path.read_text(encoding="utf-8", errors="replace")):
                found.setdefault(suite_parts.said(match.group(2)).strip(), path)
    except Exception:  # noqa: BLE001 - the failure messages alone, as before
        return {}
    return found


def _a_null_from_the_product(path: Path | None, name: str, said: str) -> bool:
    """Whether test `name` in `path` failed reading a field off nothing the product's answer gave it; never raises."""
    readers = _NOTHING_FROM_THE_PRODUCT.get(path.suffix.lower()) if path is not None else None
    if readers is None:
        return False
    try:
        return readers[0](path.read_text(encoding="utf-8", errors="replace"), name, said)
    except Exception:  # noqa: BLE001 - not read, not excused: the patterns judge it as before
        logger.debug("Could not read where %s took what it read", name, exc_info=True)
        return False


#: A matcher handed a promise turned to text: the test compared the promise, not its value, and no product changes
#: that. Measured on one run: `String(res?.headerValue('content-type'))` failed two right tests against `text/html`.
_A_PROMISE_RECEIVED = re.compile(r"Received(?: string| value)?:\s*\"\[object Promise\]\"")
#: A matcher given no value: the product answered without what the test reads, which is the product's to fix.
_A_MATCHER_MET_NOTHING = re.compile(r"Matcher error:[\s\S]{0,200}?Received(?: has value)?:\s*(?:undefined|null)\b")
#: The product answered something that is not JSON where JSON was read - its error page, a plain-text status. The
#: runner quotes the start of what it was given. Measured on one run: nine tests read an "Internal Server Error" as
#: JSON, and the suite went back to its writers for about 40 minutes instead of the product to its fixers.
_THE_PRODUCT_ANSWERED_NOT_JSON = re.compile(r"Unexpected token [^\n]{0,8}, \"[^\n]{0,40}\"\.{3} is not valid JSON")


def raised_in_a_product_file(repo_root: str | Path, message: str) -> str:
    """The project file a failure's error was raised in, when it is the product's and not a test's; "".

    The raising frame is a script runtime's first frame or Python's last, libraries passed over
    (`first_failing_step.where_it_threw`'s reading); it is found in the project by the longest tail of its path, so an
    absolute path in a container finds the same file. A test file, a test helper or a file in the suite's own folder is
    not the product's. Measured on one run: a `NameError` raised at line 141 of the service's own module, in the output
    a test quoted, was sent to the suite's writer seven times as "an error in the test's own code".
    """
    from app.acceptance import first_failing_step as steps

    where = location(repo_root)
    if where is None:
        return ""
    project, acceptance_dir = where
    base = Path(repo_root) / project
    said = steps._plain(message)  # noqa: SLF001 - the same reading of a failure as its frame readers
    scripts = [m.group(1) for m in steps._A_SCRIPT_FRAME.finditer(said) if not steps._A_LIBRARY.search(m.group(1))]
    pythons = [m.group(1) or m.group(3) for m in steps._A_PYTHON_FRAME.finditer(said)]
    pythons = [path for path in pythons if not steps._A_LIBRARY.search(path)]
    raised = scripts[0] if scripts else (pythons[-1] if pythons else "")
    return _the_product_s_file(base, acceptance_dir, raised) if raised else ""


def _the_product_s_file(base: Path, acceptance_dir: str, named: str) -> str:
    """The project file `named` is, by the longest tail of its path found under `base`, when it is the product's code
    and not a test, a test helper or a file in the suite's own folder; ""."""
    from app.analysis.file_kinds import classify_file

    parts = [part for part in str(named).replace("\\", "/").split("/") if part and part != "."]
    for start in range(len(parts)):
        relative = "/".join(parts[start:])
        try:
            found = (base / relative).is_file()
        except OSError:
            found = False
        if not found:
            continue
        first = relative.split("/", 1)[0]
        if first == acceptance_dir.strip("/").split("/", 1)[0] or classify_file(relative) != "application":
            return ""
        return relative
    return ""


#: A path a line names: a word with a file suffix, perhaps with a folder and a line number after it.
_A_PATH_NAMED = re.compile(r"[\w.\-/]*[\w\-]\.[A-Za-z]{1,5}\b")


def product_files_named(repo_root: str | Path, text: str) -> list[str]:
    """The product's own files `text` names - project files of code, not tests, helpers or the suite's own - in order."""
    where = location(repo_root)
    if where is None:
        return []
    project, acceptance_dir = where
    base = Path(repo_root) / project
    found: list[str] = []
    for named in _A_PATH_NAMED.findall(str(text or "")):
        relative = _the_product_s_file(base, acceptance_dir, named.strip("./") if named.startswith("./") else named)
        if relative and relative not in found:
            found.append(relative)
    return found


def _the_service_logged_it(logged: list[str], said: str, patterns: list[re.Pattern[str]]) -> bool:
    """Whether the error line a test-bug pattern found is one the service itself logged: the product raised it."""
    if not logged:
        return False
    for line in said.splitlines():
        text = re.sub(r"^\s*E\s+", "", line).strip()
        if len(text) >= 12 and any(p.search(text) for p in patterns) and any(text in error for error in logged):
            return True
    return False


def tests_that_broke_themselves(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Failures caused by the tests' own code, by the pack's own patterns.

    Before the product is built every test fails, so "it fails" says nothing;
    why it fails says a lot. A missing control, endpoint or function is the
    product not existing yet. An error the test's own code throws means the
    test can never pass, whatever is built - and a suite locked with one is a
    definition of done no product can meet.
    """
    found = contract.the_pack(repo_root)
    if found is None:
        return []
    patterns = [re.compile(pattern, re.I | re.M) for pattern in found[0].test_bugs]
    sources = _the_tests_sources(repo_root)
    files = _the_tests_files(repo_root)
    where = location(repo_root)
    logged = the_errors_a_service_logged(repo_root, where[0]) if where else []
    server_log = str(getattr(result, "server_log", "") or "")
    logged += [line.strip() for line in server_log.splitlines() if _AN_EXCEPTION_LINE.match(line.strip())]
    broken = []
    for test in result.report.tests:
        if test.outcome != "failed":
            continue
        message = test.message or ""
        name = str(test.name or "").strip()
        body, suffix = sources.get(name, ("", ""))
        written = next((p for p in _SOURCE_BUGS.get(suffix, ()) if re.search(p, body)), None)
        if written is not None:
            line = next((l.strip() for l in body.splitlines() if re.search(written, l)), "")
            from app.stacks.packs import _javascript

            why = _javascript.TEST_SOURCE_BUG_WHY.get(
                written, "keeps a promise as a value where the value was meant - await it")
            broken.append(
                f"`{test.name}` cannot pass whatever is built: its own code `{line[:200]}` {why}. Fix the test so "
                "that it can pass once the product works."
            )
            continue
        # The runner's own words only: the page tree and the service log the harness appends carry the product's
        # errors (`TypeError` on a page, a traceback), which are the product's. And a matcher met a value the product
        # never gave - `expect(received).toMatch(expected)` ... `Received has value: undefined` - is the product's
        # too: measured on one run, a missing `Location` header reopened the suite twice as "the test's own code".
        said = message.split(_PAGE_MARK, 1)[0].split(_SERVICE_ERRORS_MARK, 1)[0]
        if failed_because_the_product_did_not_start(said):
            # The product's start trace, not the test's code: its `NameError` or `TypeError` is the product's.
            continue
        if _A_PROMISE_RECEIVED.search(said):
            broken.append(
                f"`{test.name}` cannot pass whatever is built: its matcher received `[object Promise]` - the test "
                "turned a call that returns a promise into text before awaiting it. Await the call and compare its "
                "value. Fix the test so that it can pass once the product works."
            )
            continue
        if _A_MATCHER_MET_NOTHING.search(said) or _THE_PRODUCT_ANSWERED_NOT_JSON.search(said):
            continue
        # A field read off nothing the product's answer gave - a helper's `ok() ? json() : null` on a refused request:
        # the product's. Measured on one run: a refused sign-in read as four tests' own code took four passes of the
        # suite's writers, one test each, and the product's sign-in never reached a fixer.
        if _a_null_from_the_product(files.get(name), name, said):
            continue
        if any(pattern.search(said) for pattern in patterns):
            # Raised in the product's own code, or the very error the service logged: the product's, not the test's.
            if raised_in_a_product_file(repo_root, message) or _the_service_logged_it(logged, said, patterns):
                continue
            first = next((line.strip() for line in said.splitlines() if line.strip()), "")
            # The line the pattern found is the reason; the first line may be only where. Measured on one run: a
            # setup error read "failed on setup with "file .../test_items.py, line 8", its reason - `fixture
            # 'auth_token' not found` - three lines down, and the writer sent back twice did not fix what it was
            # never told.
            reason = next((line.strip() for line in said.splitlines()
                           if line.strip() and any(pattern.search(line) for pattern in patterns)), "")
            why = first if not reason or reason in first else f"{first[:200]} ... {reason[:200]}"
            broken.append(
                f"`{test.name}` fails because of an error in the test's own code, not because the "
                f"product is unbuilt: {why[:420]}. Fix the test so that it can pass once the "
                "product works."
            )
    return broken


#: A failed locator that filters records by one text and looks inside for another: `filter({ hasText: 'Old' }).getByText('New')`.
_A_FILTER_THEN_A_TEXT = re.compile(
    r"""filter\(\s*\{\s*hasText:\s*(['"`])(?P<held>[^'"`]+)\1\s*\}\s*\)\s*\.getByText\(\s*(['"`])(?P<sought>[^'"`]+)\3""")
#: The runner's word that the locator found nothing.
_FOUND_NOTHING = re.compile(r"element\(s\) not found|resolved to 0 elements|Expected: visible", re.I)


#: A record filtered by a pattern anchored to its whole text: `filter({ hasText: /^Title$/ })`.
_A_WHOLE_TEXT_FILTER = re.compile(r"""filter\(\s*\{\s*hasText:\s*/\^(?P<text>[^/\n]+?)\$/\w*\s*\}\s*\)""")


def tests_that_match_a_record_by_its_whole_text(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Each failing page test that filtered records by `/^text$/`, found none, while the page showed that text.

    `hasText` reads a record's whole text - its controls' labels too ("Done", "Delete") - so a pattern anchored at
    both ends matches no record that holds a control, on every product. Measured on one run: a test rewritten by a
    dispute used `/^Filter test active$/`, failed on a page showing that record, and the run went on to fix the
    product. Only a test whose failure shows that locator and a page that shows the text.
    """
    tests = list(getattr(getattr(result, "report", None), "tests", None) or [])
    found, seen = [], set()
    for test in tests:
        if test.outcome != "failed" or str(test.name) in seen:
            continue
        message = str(test.message or "")
        hit = _A_WHOLE_TEXT_FILTER.search(message)
        page = message.split(_PAGE_MARK, 1)[1] if _PAGE_MARK in message else ""
        if hit is None or hit.group("text") not in page:
            continue
        seen.add(str(test.name))
        found.append(
            f"`{test.name}` cannot pass whatever is built: it finds a record with `/^{hit.group('text')}$/`, which must "
            "match the record's whole text - its controls' names too - so it matches none, though the page shows "
            f"'{hit.group('text')}'. Match the text without anchoring it to the whole record. Fix the test so that it "
            "can pass once the product works."
        )
    return found


def tests_that_follow_a_record_by_the_text_they_change(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Each failing page test that held a record by one text, typed another into it, and looked for the new one inside.

    A locator is read again each time it is used, so once the edit lands no record has the old text and the lookup
    finds nothing - on every product that edits as it should. Measured on one run: three locked edit tests held
    `filter({ hasText: 'Old title' })` and then sought 'New title' inside it; fixers spent nine fix stages on a right
    product. Only a test whose failure shows that very locator and whose own code typed the text it sought.
    """
    tests = list(getattr(getattr(result, "report", None), "tests", None) or [])
    if not tests:
        return []
    sources = _the_tests_sources(repo_root)
    found, seen = [], set()
    for test in tests:
        if test.outcome != "failed" or str(test.name) in seen:
            continue
        seen.add(str(test.name))
        message = str(test.message or "")
        hit = _A_FILTER_THEN_A_TEXT.search(message)
        if hit is None or not _FOUND_NOTHING.search(message):
            continue
        held, sought = hit.group("held"), hit.group("sought")
        body = next((b for name, (b, _) in sources.items() if name and name in str(test.name or "")), "")
        typed = re.search(rf"""\.fill\(\s*(['"`]){re.escape(sought)}\1""", body)
        if held == sought or held in sought or typed is None:
            continue
        found.append(
            f"`{test.name}` cannot pass whatever is built: it holds the record by `filter({{ hasText: '{held}' }})`, "
            f"types '{sought}' into it, then looks for '{sought}' inside that same locator - which is read again and, "
            f"once the change lands, finds no record with '{held}'. Find the record again by '{sought}' after the "
            "change. Fix the test so that it can pass once the product works."
        )
    return found


#: A test's own setup calling something with arguments it does not take, in each runtime's words.
_A_CALL_IT_DOES_NOT_TAKE = re.compile(
    r"(?P<callee>[A-Za-z_$][\w$.]*)\(\) (?:got an unexpected keyword argument|takes \d+ positional|"
    r"missing \d+ required positional)|(?P<js>[A-Za-z_$][\w$.]*) is not a (?:function|constructor)")
#: How many tests sharing one setup failure make it the setup's, not one test's.
SHARED_SETUP_FAILURES = 2


def tests_broken_by_their_own_setup(repo_root: str | Path, result: AcceptanceResult | None) -> list[str]:
    """Tests that fail in a setup they share, calling something the product does not define with arguments it rejects.

    Measured on one run: 18 tests failed at setup with `Client.__init__() got an unexpected keyword argument 'app'` -
    a test library's call the installed version no longer takes. No product change could reach them, and six fix
    stages went at the product for about 45 minutes before a dispute sent the suite back. A call to something the
    product defines (its own app factory) is the product's to answer for, and is left alone.
    """
    if result is None or not result.ran:
        return []
    from app.acceptance import start_output

    groups: dict[str, list[str]] = {}
    for test in result.report.tests:
        message = str(test.message or "")
        if (test.outcome != "failed" or not start_output._AT_SETUP.search(message)
                or failed_because_the_product_did_not_start(message)):
            continue
        found = _A_CALL_IT_DOES_NOT_TAKE.search(message)
        if found:
            groups.setdefault(found.group(0), []).append(str(test.name))
    if not groups:
        return []
    sources = _the_product_s_own_sources(repo_root)
    problems = []
    for said, names in groups.items():
        if len(names) < SHARED_SETUP_FAILURES:
            continue
        found = _A_CALL_IT_DOES_NOT_TAKE.search(said)
        callee = (found.group("callee") or found.group("js") or "").split(".")
        name = next((part for part in callee if part and part not in ("__init__", "prototype")), "")
        if not name or re.search(rf"(?:\bclass|\bdef|\bfunction|\bconst|\blet|\bvar)\s+{re.escape(name)}\b", sources):
            continue
        problems.append(
            f"{len(names)} tests fail in the setup they share, before any of them reaches the product: `{said}`. "
            f"`{name}` is not part of the product - it is a library the suite calls - so no change to the product "
            f"can make these pass. Fix the shared setup so it calls `{name}` the way the installed version takes: "
            + ", ".join(f"`{n}`" for n in names[:4]) + (" and more" if len(names) > 4 else "") + "."
        )
    return problems[:3]


def _the_product_s_own_sources(repo_root: str | Path) -> str:
    """The text of the product's own source files, the suite and installed packages left out."""
    where = location(repo_root)
    project = Path(repo_root) / where[0] if where else None
    if project is None or not project.is_dir():
        return ""
    suite_dir = directory(repo_root)
    texts = []
    for path in files_under(project, _NOT_THE_PAGE_S):
        if not path.is_file() or path.suffix.lower() not in _PAGE_SOURCES:
            continue
        relative = path.relative_to(project)
        if _NOT_THE_PAGE_S & set(relative.parts) or (suite_dir is not None and suite_dir in path.parents):
            continue
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace")[:200_000])
        except OSError:
            continue
    return "\n".join(texts)


#: A page runner refusing a locator that matched several elements, and the name it was asked for, in its own words.
_MATCHED_SEVERAL = re.compile(
    r"""strict mode violation:.{0,120}?name\s*[=:]\s*['"]([^'"]{1,60})['"].{0,60}?resolved to (\d+) elements""",
    re.I | re.S)


def tests_finding_a_per_record_control_on_the_whole_page(
    repo_root: str | Path, result: AcceptanceResult | None, brief_text: str
) -> list[str]:
    """Failed tests that looked for a control every record has across the whole page, so the runner found several.

    Measured on one run: the brief gave each bookmark a "Delete" control, three tests asked the whole page for it, the
    runner refused with "resolved to 4 elements", and fixers went at a product that drew one per bookmark as it should.
    A control the brief gives the page once is the product's to answer for when it is drawn twice, and is left alone.
    """
    if result is None or not getattr(result, "ran", False):
        return []
    problems = []
    for test in getattr(getattr(result, "report", None), "tests", None) or ():
        if test.outcome != "failed":
            continue
        found = _MATCHED_SEVERAL.search(str(test.message or ""))
        if not found or not found.group(1):
            continue
        name = found.group(1)
        if not re.search(rf"\beach\b[^.\n]*\"{re.escape(name)}\"", brief_text or "", re.I):
            continue
        problems.append(
            f"`{test.name}` looks for \"{name}\" across the whole page, and the brief gives one to each record, so it "
            f"found {found.group(2)} and the runner refused. No product can pass it. Find the record first, then the "
            f"\"{name}\" inside it."
        )
    return problems[:6]


def tests_left_behind_by_their_own_change(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Failed tests that looked for a change through a locator found by the text it replaced.

    See the pack's `locator_left_behind`: the page shows the new text, the
    locator was found by the old, so the test cannot pass on a product that
    made the change.
    """
    found = contract.the_pack(repo_root)
    if found is None:
        return []
    pack = found[0]
    broken = []
    for test in result.report.tests:
        if test.outcome != "failed":
            continue
        left = pack.locator_left_behind(test.message or "") if pack.locator_left_behind else None
        if left is not None:
            old, new = left
            broken.append(
                f"`{test.name}` looks for \"{new}\" through a locator it found by \"{old}\". The page "
                f"it failed on shows \"{new}\" and no longer shows \"{old}\", so the change was made "
                "and the test cannot see it. Find the item again by the text it shows now."
            )
            continue
        value = pack.filtered_by_a_field_value(test.message or "") if pack.filtered_by_a_field_value else None
        if value is not None:
            broken.append(
                f"`{test.name}` looks inside an item found by the text \"{value}\", and the page it "
                f"failed on shows \"{value}\" only as the value of a field - a field's value is not "
                "the text of what holds it, so the item stops matching the moment it is edited. Find "
                "what the edit shows by its label or name on the page, not inside the item."
            )
    return broken


def tests_the_runner_never_ran(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Tests the suite's files declare for a criterion that the runner's report never lists.

    Counted from the text, a test is there; the runner may never collect it. One
    run's suite left a test unclosed, so the next two - its only tests of two
    criteria - were written inside its body: Playwright never registered them,
    the criteria read "untested" from the day the suite was locked, and each
    round handed them to the product's fixers, who cannot change the suite.

    Only titles that name a criterion and hold no template expression, so a
    title built at run time is not taken for one that never ran.
    """
    if not result.ran or not result.report.found or not result.report.tests:
        return []
    reported = [test.name for test in result.report.tests]
    missing = []
    # A test of a criterion a later sprint delivers is left out of this sprint's run on purpose (the run is
    # filtered to what is due), so its absence from the report is not a test the runner cannot collect (LF.1912).
    from app.acceptance import sprint_scope

    later = set(sprint_scope.not_yet_due(repo_root))
    lost: list[tuple[str, str]] = []
    for shown, name in declared_tests(repo_root):
        tags = junit.tags_in(name)
        if not tags or "${" in name:
            continue
        if later and all(tag in later for tag in tags):
            continue
        if _in_the_report(name, reported):
            continue
        lost.append((shown, name))
    if not lost:
        return []
    # The report, not the writers, lost them (LF.2186): measured on Node 24, a run whose child processes force-exited
    # reported the first 20 of a file's 33 right top-level tests, and five rounds sent the other 13 back to the writers.
    cut_short = _what_the_report_lost(repo_root, result.report, lost)
    if cut_short:
        logger.warning(
            "The runner's report was read incompletely - it holds %d test(s) and %s - so %d declared test(s) are not "
            "taken for tests the runner never collects; the writers are not told to change them: %s",
            len(result.report.tests),
            f"counts {result.report.counted}" if result.report.counted is not None else "ends before the file does",
            len(cut_short), "; ".join(f"{shown}: {name}" for shown, name in cut_short[:6]))
    for shown, name in lost:
        if (shown, name) in cut_short:
            continue
        missing.append(
            f"`{name}` in {shown} is written but the runner never ran it: it is not in the "
            "runner's report at all, so its criterion is untested whatever is built. "
            + (_a_file_the_runner_does_not_collect(repo_root, shown)
               or _replaced_by_a_later_definition(repo_root, shown, name)
               or "A test written inside another test's body, or after a block left unclosed, is never "
                  "collected. Make it a test of its own.")
        )
    return missing


def _in_the_report(name: str, reported: Sequence[str]) -> bool:
    """Whether a title read from the suite's text is one the report holds.

    A title read from the text stops at an escaped quote - `a task\\'s` reads as `a task\\` - so what precedes the
    escape is what is matched.
    """
    return any(name.split("\\", 1)[0] in ran for ran in reported)


#: Source files whose brackets `syntax_balance.outside_every_bracket` reads.
_BRACKETED_SUITE_FILES = frozenset({".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx"})


def _what_the_report_lost(
    repo_root: str | Path, report: junit.Report, lost: list[tuple[str, str]],
) -> list[tuple[str, str]]:
    """Of the declared tests missing from `report`, those its runner ran or would have run: the report lost them.

    Every one, when the report counts more tests than it holds - it was read in part. Otherwise, in each file the
    report holds tests of, those declared after the last of them and outside every bracket: a test written at the top
    level of a file the runner loaded is collected, so missing only from the file's end it was cut from the report.
    A test inside another's body, or after a block left unclosed, is inside a bracket and stays the writers'. Never
    raises.
    """
    try:
        if report.counted is not None and report.counted > len(report.tests):
            return list(lost)
        from app.analysis.syntax_balance import outside_every_bracket

        reported = [test.name for test in report.tests]
        root = Path(repo_root)
        cut: list[tuple[str, str]] = []
        for shown in dict.fromkeys(shown for shown, _ in lost):
            path = root / shown
            if path.suffix.lower() not in _BRACKETED_SUITE_FILES:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            declared = [(match.start(), suite_parts.said(match.group(2))) for match in _TITLED.finditer(text)]
            held = [at for at, name in declared if _in_the_report(name, reported)]
            if not held:
                continue  # none of the file's tests ran: the file, not the report (`_a_file_the_runner_does_not_collect`)
            after = [(at, name) for at, name in declared if at > max(held) and (shown, name) in lost]
            top = outside_every_bracket(text, [at for at, _ in after])
            cut += [(shown, name) for at, name in after if at in top]
        return cut
    except Exception:  # noqa: BLE001 - the writers' finding stands
        logger.debug("Could not tell whether the runner's report was cut short", exc_info=True)
        return []


def rename_files_the_runner_skips(repo_root: str | Path) -> list[str]:
    """Rename suite files the runner skips only for their name's separator (`delete_spec.js` for `*.spec.js`); what moved.

    Measured on one run: QA wrote five files named `<x>_spec.js` where the runner collects `*.spec.js`. Told each
    time that the name was the reason, it wrote right-named copies of three and left two, and after five rounds the
    run failed with a suite that proved nothing. Only a pattern `*<suffix>` whose suffix starts with a dot, only a
    name that ends in `_` or `-` and the rest of that suffix, and only when the right name is free. Never raises.
    """
    try:
        from fnmatch import fnmatch

        record = contract.read(repo_root) or {}
        pattern = str(record.get("acceptance_pattern") or "")
        if not (pattern.startswith("*.") and "*" not in pattern[1:]):
            return []
        suffix = pattern[1:]
        folder = Path(repo_root) / str(record.get("project") or "") / str(record.get("acceptance_dir") or "")
        if not folder.is_dir():
            return []
        moved: list[str] = []
        for path in sorted(folder.rglob("*")):
            name = path.name
            if not path.is_file() or "node_modules" in path.parts or fnmatch(name, pattern):
                continue
            for separator in ("_", "-"):
                if name.endswith(separator + suffix[1:]) and len(name) > len(suffix):
                    target = path.with_name(name[: -len(suffix)] + suffix)
                    if not target.exists():
                        path.rename(target)
                        root = Path(repo_root)
                        moved.append(f"{path.relative_to(root).as_posix()} -> {target.relative_to(root).as_posix()}")
                    break
        if moved:
            logger.warning("Renamed suite files the runner skipped by their names: %s", "; ".join(moved))
        return moved
    except Exception:  # noqa: BLE001 - the review's own finding stands
        logger.debug("Could not rename the suite files the runner skips", exc_info=True)
        return []


#: A test's fixture argument written as one destructured object: `async ({ request, page }) =>`.
_THE_FIXTURE_ARGUMENT = re.compile(r"async\s*\(\s*\{([^{}()]*)\}\s*\)\s*=>")


def correct_reads_of_the_fixture_s_baseurl(repo_root: str | Path) -> list[str]:
    """Put `baseURL` for `request.baseURL` in each test that reads it, adding `baseURL` to its fixtures; what changed.

    Measured on two runs: told the exact lines to change (`reads_of_what_the_test_does_not_have`), QA left
    `request.baseURL` - `undefined` on every product - through three review rounds and the suite was locked with
    it. The correction is mechanical and the harness makes it, as it renames a file the runner skips. Only in a
    test whose fixtures are one destructured object it can read; any other is left to the review's finding.
    Never raises.
    """
    changed: list[str] = []
    try:
        if contract.the_pack(repo_root) is None:
            return []
        root = Path(repo_root)
        for path in suite_files(repo_root):
            if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if not _THE_FIXTURE_S_BASEURL.search(text):
                continue
            starts = [m.start() for m in _A_TEST_CALL.finditer(text)] + [len(text)]
            pieces, done, at = [], 0, 0
            for begin, end in zip(starts, starts[1:]):
                block = text[begin:end]
                argument = _THE_FIXTURE_ARGUMENT.search(block)
                if not _THE_FIXTURE_S_BASEURL.search(block) or argument is None:
                    continue
                names = [part.strip() for part in argument.group(1).split(",") if part.strip()]
                head = block[:argument.end()]
                if "baseURL" not in names:
                    inner = argument.group(1)
                    spaced = inner.rstrip() + ", baseURL" + inner[len(inner.rstrip()):]
                    head = block[:argument.start(1)] + spaced + block[argument.end(1):argument.end()]
                pieces += [text[at:begin], head, _THE_FIXTURE_S_BASEURL.sub("baseURL", block[argument.end():])]
                at, done = end, done + 1
            if done:
                path.write_text("".join(pieces) + text[at:], encoding="utf-8")
                changed.append(f"{path.relative_to(root).as_posix()}: `request.baseURL` -> `baseURL` in {done} test(s)")
        if changed:
            logger.warning("Corrected reads of the request fixture's baseURL: %s", "; ".join(changed))
    except Exception:  # noqa: BLE001 - the review's own finding stands
        logger.debug("Could not correct the reads of request.baseURL", exc_info=True)
    return changed


def _replaced_by_a_later_definition(repo_root: str | Path, shown: Any, name: str) -> str:
    """Why `name` in `shown` never runs when a later definition of the same name replaces the one holding it; "".

    Measured on one run: told only "make it a test of its own", three rounds of writers left a test inside a class a
    second class of the same name replaced, and the run ended failed (LF.2204).
    """
    from app.acceptance import shadowed_definitions

    try:
        path = Path(repo_root) / str(shown)
        return shadowed_definitions.why_never_collected(
            path.read_text(encoding="utf-8", errors="replace"), path.suffix, name)
    except Exception:  # noqa: BLE001 - the general advice stands
        return ""


def _a_file_the_runner_does_not_collect(repo_root: str | Path, shown: Any) -> str:
    """Why a file's tests never run when its name is not one the runner collects; "" when it is, or unknown.

    Measured on a small-model run: a TypeScript service's QA wrote `api.spec.ts` where the runner collects
    `*.spec.js`; four rounds said only "make it a test of its own", the model kept the file, and the run
    failed with a suite that proved nothing.
    """
    try:
        from fnmatch import fnmatch

        pattern = str((contract.read(repo_root) or {}).get("acceptance_pattern") or "")
        name = Path(str(shown)).name
        if pattern and not fnmatch(name, pattern):
            return (f"The file's name is the reason: the runner collects only files matching `{pattern}` in the "
                    f"acceptance folder, and `{name}` does not match, so nothing in it ever runs. Put its tests in a "
                    f"file whose name matches `{pattern}` (write the test code in the language that pattern names).")
    except Exception:  # noqa: BLE001 - the general advice stands
        return ""
    return ""


#: What a runner prints when the product it should test never came up: the
#: server it starts exited, or the build that server serves failed.
#: A run that reached no test because another process held its address is not this: it measured nothing
#: (`unmeasured.ADDRESS_TAKEN`, read first in `run`).
_NEVER_STARTED = re.compile(
    r"(?:webServer was not able to start|Process from config\.webServer|Timed out waiting \d+ms from config\.webServer|Build failed in|"
    r"\berror during build\b|Address already in use|EADDRINUSE|"
    r"(?:server|service) (?:exited|did not start|failed to start))",
    re.I,
)
#: The start of every "the product did not start" problem.
PRODUCT_DID_NOT_START = "The product did not start for the acceptance suite"


def failed_because_the_product_did_not_start(message: Any) -> bool:
    """Whether a test's failure says, in the runner's own words, that the product it tests never came up.

    Such a failure measures nothing about the test: every test of a product that does not start fails that way, and
    the start's own trace (a product's `NameError`, its database error) is the product's. Measured on one run: each
    test of a repair request was shown "failed on setup with "Failed: The service did not start: ...", and the suite
    writer, sent for two tests, tried six times to edit the product's database module instead.
    """
    said = str(message or "").split(_PAGE_MARK, 1)[0].split(_SERVICE_ERRORS_MARK, 1)[0]
    return bool(_NEVER_STARTED.search(said))


def the_product_did_not_start_when_last_measured(repo_root: str | Path) -> bool:
    """Whether the suite's last measurement says the product did not start for it. Never raises.

    Its problem says so, or every test that failed did only because the product did not start, and they were most
    of the tests run.
    """
    try:
        saved = last_result(repo_root) or {}
        if str(saved.get("problem") or "").startswith(PRODUCT_DID_NOT_START):
            return True
        tests = [test for key in ("criteria", "change_requests") for item in (saved.get(key) or {}).values()
                 for test in item.get("tests") or []]
        failed = [test for test in tests if test.get("outcome") == "failed"]
        passed = sum(1 for test in tests if test.get("outcome") == "passed")
        return bool(failed) and len(failed) >= passed and all(
            failed_because_the_product_did_not_start(test.get("message")) for test in failed)
    except Exception:  # noqa: BLE001 - nothing known, the request goes as it did
        logger.debug("Could not read whether the product started", exc_info=True)
        return False

#: A line of a failed start that says what went wrong, rather than where.
_STATES_A_CAUSE = re.compile(
    r"\berror\b|\bfailed\b|cannot find|could not|not found|not exported|unresolved|no module named|"
    # A name ending so is an exception's, in any language: `RuntimeError`, `OperationalError`, `IllegalStateException`.
    r"\w(?:error|exception)\b|\bexception\b|is not defined|required",
    re.I,
)

#: A place in a file, as runtimes print one in a trace: `path:12`, `path:12:5`,
#: `path(12)`, `path(12,5)`, `File "path", line 12`, `path:line 12`.
_A_PLACE = re.compile(
    r"""(?P<path>(?:[A-Za-z]:)?[\w@~.$/\\-]*?[\w$-]+\.[A-Za-z][A-Za-z0-9]{0,7})"""
    r"""(?=",\s*line\s+\d+|:line\s+\d+|:\d+|\(\d+(?:,\s*\d+)?\))"""
)
#: The product's frames kept from a failed start, the ones nearest the error.
MOST_PRODUCT_FRAMES = 4
#: Files of the product looked at, at most, to tell its frames from the rest.
_MOST_PRODUCT_FILES = 20_000

#: A start that failed opening its data file: SQLite's own words, in any
#: language's binding, or a missing file of a database's suffix.
_A_DATA_FILE_NOT_OPENED = re.compile(
    r"unable to open (?:the )?database file|SQLITE_CANTOPEN|"
    r"(?:ENOENT|no such file or directory|cannot find the path)[^\n]{0,160}\.(?:db|sqlite3?)\b|"
    r"\.(?:db|sqlite3?)\b[^\n]{0,160}(?:ENOENT|no such file or directory|cannot find the path)",
    re.I,
)


def _the_product_s_files(root: str | Path | None) -> list[str]:
    """The workspace's files, by path from its root, outside the folders a tool fills."""
    if not root:
        return []
    import os

    from app.tools.repository import INSTALLED_DIRECTORIES

    base = Path(root)
    found: list[str] = []
    for directory, folders, names in os.walk(base):
        folders[:] = [f for f in folders if f not in INSTALLED_DIRECTORIES and not f.startswith(".")]
        found.extend(Path(directory, name).relative_to(base).as_posix() for name in names)
        if len(found) >= _MOST_PRODUCT_FILES:
            break
    return found


def _names_the_product(line: str, root: str | Path | None, files: list[str]) -> bool:
    """Whether a trace line names a place in one of the product's own files.

    Whatever the language: a file of the product, not one in a folder a tool
    fills, by its path from the workspace, from a folder inside it, from the
    root of another mount, or - as a JVM prints it - by its name alone.
    """
    from app.tools.repository import INSTALLED_DIRECTORIES

    prefix = str(Path(root)).rstrip("/") + "/" if root else ""
    names = {path.rsplit("/", 1)[-1] for path in files}
    for match in _A_PLACE.finditer(line):
        place = match.group("path").replace("\\", "/")
        if prefix and place.startswith(prefix):
            place = place[len(prefix):]
        while place.startswith("./"):
            place = place[2:]
        place = place.lstrip("/")
        if not place or any(part in INSTALLED_DIRECTORIES for part in place.split("/")):
            continue
        if "/" not in place:
            if place in names:
                return True
            continue
        if any(path == place or path.endswith("/" + place) or place.endswith("/" + path) for path in files):
            return True
    return False


def _where_its_data_lives(root: str | Path | None) -> str:
    """The run's pack's own words on where the product keeps its data, or ""."""
    try:
        from app.stacks.contract import the_pack

        found = the_pack(root) if root else None
        return " ".join(str(found[0].data_store or "").split()) if found else ""
    except Exception:  # noqa: BLE001 - a hint without it is the hint as it was
        return ""

#: A service's own words that it is up and taking requests, across servers and languages.
_LISTENING = re.compile(
    r"Listening at|listening on|Uvicorn running on|Running on https?://|Server (?:is )?(?:running|listening|started)|"
    r"Now listening on|Application startup complete|started server on|Puma starting|Started \w+ in \d|"
    # A development server's own start line, and a connection it accepted: PHP's (found on the language sweep).
    r"Development Server \(https?://[^)]*\) started|\d+\.\d+\.\d+\.\d+:\d+ Accepted\b",
    re.I,
)
#: An HTTP status a request was answered with, as clients and test runners print it.
_AN_HTTP_STATUS = re.compile(
    r"HTTP Error ([45]\d\d)|\b([45]\d\d) (?:Not Found|NOT FOUND|Method Not Allowed|Internal Server Error)\b|"
    r"\bstatus(?: code)?[\s:=]+([45]\d\d)\b",
)


#: What `_it_listened_and_answered` says when the product listened and its log names no status.
NO_STATUS_SHOWN = "no status the log shows"


def _it_listened_and_answered(text: str) -> str:
    """The HTTP status the readiness request was answered with, when the output shows the service listening; else "".

    A service that started and listened, and answered the suite's readiness
    request with an error status, was reported as never having started.
    Measured on a measured run: gunicorn listened, the readiness request to
    the health route answered 404 for thirty seconds, the suite said "did not
    start", and four fixes in two sprint attempts rewrote start-up code and
    password hashing - each reverted - while the routes were never registered.
    The 404 sat in the output past the six cause lines the excerpt keeps.
    """
    if not _LISTENING.search(text):
        return ""
    found = _AN_HTTP_STATUS.search(text)
    if found:
        return next((group for group in found.groups() if group), "")
    # Listening, and the readiness request never answered with a success, with no status in the log: measured on one
    # run, a PHP development server accepted and closed the request every second for 60 s while every route answered
    # 500, and the defect said only that the product did not start - two fix rounds and a re-plan.
    return NO_STATUS_SHOWN if _NEVER_STARTED.search(text) else ""


#: The port a line saying the service is up names: "port 8080", "on :8080", "http://localhost:3000".
_A_PORT_IT_NAMES = re.compile(r"(?:\bport(?:\(s\))?[\s:=]+|(?:localhost|0\.0\.0\.0|127\.0\.0\.1|\[::\]|\bon\s+)\s*:)(\d{2,5})\b", re.I)
#: Below this a port was chosen by the product: the suite gives a free port the system picks, far above it.
_A_PORT_OF_ITS_OWN = 10_000


def _a_fixed_port_it_listens_on(text: str) -> str:
    """The port of its own the output shows the service listening on, in place of the one it was given; "".

    LF.1893, measured on one Java run: the settings file lost `server.port`, the service listened on 8080, the suite
    asked on the port in `PORT` until it timed out, and the defect said "how it starts is not what is wrong" - five
    minutes a measurement, with the fixers sent to the routes.
    """
    named = [port for line in text.splitlines() if _LISTENING.search(line) or "started on port" in line.lower()
             for port in _A_PORT_IT_NAMES.findall(line)]
    return named[-1] if named and all(int(port) < _A_PORT_OF_ITS_OWN for port in named) else ""


#: A start that failed for want of a setting: a required field, an unset variable, a missing secret.
_A_MISSING_SETTING = re.compile(
    r"Field required|environment variable[^\n]{0,60}(?:not set|is required|missing)|"
    r"(?:KeyError|Missing|missing|not set)[^\n]{0,40}(?:SECRET|_KEY|TOKEN|PASSWORD|DSN|DATABASE_URL)\b|"
    r"(?:SECRET|_KEY|TOKEN|PASSWORD|DATABASE_URL)[^\n]{0,40}(?:is not set|is required|must be set|not defined)",
    re.I,
)


#: A request that found nothing listening, or a connection cut: what every test after the service exited sees.
_THE_SERVICE_WAS_GONE = re.compile(r"\b(?:ECONNREFUSED|ECONNRESET|socket hang up|Connection refused|Connection reset|"
                                   r"RemoteDisconnected|connect: connection refused)\b", re.I)
#: The last words of a process that died of an unhandled error, in any of the runtimes the packs start.
_A_PROCESS_DIED = re.compile(r"(?m)^(?:\[WebServer\]\s*)?(?:Node\.js v\d+|Traceback \(most recent call last\)|panic: |"
                             r"thread '[^']*' panicked|Segmentation fault|Aborted \(core dumped\)|Fatal error: )")
#: The start of every "the product crashed while the suite ran" problem.
PRODUCT_CRASHED = "The product crashed while the acceptance suite ran"


def the_product_crashed_mid_suite(report: Any, output: str) -> str:
    """The problem to record when the service died of an error part-way through and later tests found it gone; "".

    Measured on one run: two saves raced on one temp file, the second `rename` failed, the rejection went unhandled
    and Node exited mid-suite; the same product measured 15 of 16 in one round and 3 of 16 in another, every test
    after the crash failed with `ECONNREFUSED`, and each became a criterion defect whose fixer looked at its own
    route. Only when at least one test passed (the product started) and at least one failed on a connection.
    """
    tests = list(getattr(report, "tests", None) or ())
    if not any(t.outcome == "passed" for t in tests):
        return ""
    gone = [t for t in tests if t.outcome == "failed" and _THE_SERVICE_WAS_GONE.search(t.message or "")]
    died = _A_PROCESS_DIED.search(str(output or ""))
    if not gone or not died:
        return ""
    start = str(output).rfind("\n", 0, max(0, died.start() - 1200)) + 1
    trace = str(output)[start:died.end() + 200].strip()
    return (f"{PRODUCT_CRASHED}: the service died of an unhandled error after {sum(t.outcome == 'passed' for t in tests)} "
            f"test(s) had passed, and {len(gone)} later test(s) found nothing listening. Its last output:\n{trace[-1800:]}")


def every_failure_is_the_start(report: Any, root: str | Path | None = None) -> str:
    """The problem to record when every failing test failed because the product never came up; "" otherwise.

    A suite that starts the service per test (a fixture, a `beforeAll`) runs
    every test, and each fails at its setup with the service's own crash.
    The check above, asked only when no test ran, never saw it: measured on a
    gate run, a startup crash in one module (`main.py` calling a function
    `database.py` does not define) became six criterion defects, six fixers
    each rewrote their criterion's files, and all six were left open. Tests
    that need no service may pass; one failure for any other reason means
    the product started for it, and the failures are its own.
    """
    failed = [t for t in getattr(report, "tests", None) or () if t.outcome == "failed"]
    if not failed or not all(_NEVER_STARTED.search(t.message or "") for t in failed):
        return ""
    return the_product_did_not_start(failed[0].message, root)


def the_product_did_not_start(output: str, root: str | Path | None = None) -> str:
    """The problem to record when no test ran because the product never came up; "" otherwise.

    Measured on one run: a fix rewired the page, the build it served then
    failed ("App" is not exported by "src/App.tsx"), Playwright's web server
    never started, and the zero tests that ran were read as a suite that
    collects nothing - so the suite went back to QA, who cannot fix a build.
    """
    text = str(output or "")
    if not _NEVER_STARTED.search(text):
        return ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    first = next((i for i, line in enumerate(lines) if _NEVER_STARTED.search(line) or re.search(r"\berror\b", line, re.I)), 0)
    # Where it started failing, and where it ended: a traceback names its cause
    # on its last line, and six lines from the first one were all frames.
    # Measured live: a service that needed a secret the suite does not set
    # crashed on `jwt_secret_key  Field required`, and the defect showed only
    # the frames of uvicorn's start.
    head = lines[first:first + 3]
    ending = [line for line in lines[-8:] if line not in head]
    # And between them, the lines that say what went wrong. Measured live: a
    # page's build failed, the head was Playwright's own "was not able to
    # start" and the ending a Node error object's file list; the build's line
    # naming its cause - an import that does not resolve - sat between and was
    # cut, so its fixers were told the build failed and not why.
    between = lines[first + 3:max(first + 3, len(lines) - 8)]
    kept = {i for i, line in enumerate(between) if _STATES_A_CAUSE.search(line)}
    # The first and the last: a trace names what finally stopped it at its end.
    kept = set(sorted(kept)[:3] + sorted(kept)[-3:])
    # And the frames in the product's own code, with the line each ran.
    # Measured live: a service stopped at start-up on "unable to open database
    # file"; the excerpt kept only frames inside its installed packages, and
    # the one product file it named was a deprecation warning's - which the
    # fix then rewrote, while the cause sat in the module that opens the
    # database.
    files = _the_product_s_files(root)
    frames = [i for i, line in enumerate(between) if files and _names_the_product(line, root, files)]
    for i in frames[-MOST_PRODUCT_FRAMES:]:
        kept.add(i)
        if i + 1 < len(between) and not _A_PLACE.search(between[i + 1]):
            kept.add(i + 1)
    causes = [between[i][:300] for i in sorted(kept)]
    middle = ("\n...\n" + "\n".join(causes)) if causes else ""
    excerpt = ("\n".join(head) + middle + ("\n...\n" + "\n".join(ending) if ending else ""))[:2_400]
    hint = ""
    answered = _it_listened_and_answered(text)
    own_port = _a_fixed_port_it_listens_on(text) if answered == NO_STATUS_SHOWN else ""
    if own_port:
        return (f"{PRODUCT_DID_NOT_START}: no test could reach it. The product started and listens on port "
                f"{own_port}, a port of its own: the suite gives it a different one in the `PORT` environment "
                "variable and asks there, so nothing answers. Make the service listen on the port in `PORT`, in the "
                f"code or the settings file that sets its port. Its output:\n{excerpt}")
    if answered:
        # Ahead of the excerpt: a defect carries the first 1,500 characters of
        # this, and the cause is the one thing a fixer must not lose.
        lead = (
            f"The product started - its output shows it listening - but the request the suite makes to see that "
            f"it is up was answered {answered}. How it starts is not what is wrong: the route that request asks "
            "for is not served. Check that the routes are registered with the application the start command "
            "runs; a route defined in a module nothing imports is never served."
        ) if answered != NO_STATUS_SHOWN else (
            "The product started - its output shows it listening and taking the suite's requests - but the request "
            "the suite makes to see that it is up was not answered with a success. How it starts is not what is "
            "wrong: the request fails once it arrives. Run the product and ask that route yourself to see the error "
            "it answers; code every request runs - the entry file, the router, a connection opened per request - is "
            "where an error fails every route at once."
        )
        return f"{PRODUCT_DID_NOT_START}: no test could reach it. {lead} Its output:\n{excerpt}"
    if _A_DATA_FILE_NOT_OPENED.search(text):
        guide = _where_its_data_lives(root)
        hint = (
            "\nThe product could not open its data file. It builds the file's path from where it is told to keep "
            "its data, not from the folder it happens to start in, and creates that folder if it is missing."
            + (f" This setup says: {guide[:700]}" if guide else "")
        )
    elif _A_MISSING_SETTING.search(text):
        hint = (
            "\nThe product needs a setting that the suite does not give it: the suite sets only `PORT` and "
            "`DATA_DIR`. A secret or key the product needs to start has a development default, or is "
            "generated at its first start and kept under `DATA_DIR`."
        )
    return f"{PRODUCT_DID_NOT_START}: no test could reach it. Its output:\n{excerpt}{hint}"


#: A runner's own words for what it could not find or load.
_THE_RUNNER_COULD_NOT = re.compile(
    r"^.*(?:not found|no such file|cannot find|could not find|does not exist|\bERROR:|\bError:).*$", re.I | re.M)


def _where_the_runner_looked(repo_root: str | Path, result: AcceptanceResult) -> str:
    """The folder each command runs in, where the suite's files are, and what the runner said it could not find.

    Measured on one run: two commands named `test_api.py` while it sat in the suite's folder, pytest said "file or
    directory not found", and two rounds were told only that zero tests ran.
    """
    where = location(repo_root)
    said = list(dict.fromkeys(
        " ".join(line.split())[:200] for line in _THE_RUNNER_COULD_NOT.findall(_AN_ANSI_COLOUR.sub("", result.output or ""))
    ))[:3]
    text = ""
    if where:
        text += (f" Each command runs in `{where[0]}/`, so every path in it is relative to that folder; the suite's "
                 f"files are in `{where[0]}/{where[1]}/`, which a command names as `{where[1]}/<file>`.")
    if said:
        text += " The runner said: " + " | ".join(f"`{line}`" for line in said)
    return text


def vacuous_green(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Reasons this result proves nothing even though the runner complained of nothing.

    Every gate that reads "no failures" as "done" is vacuous when the runner
    collected none of what the suite declares: zero tests and exit 0 is green
    to every count, and each criterion reads "untested" - which a dispute can
    defer and a release then ship. Measured on one run: the scaffold's own
    smoke test ran zero tests, exited 0, and the setup was left to the agents.
    Unlike the round's other problems, these are never waivable by a round
    count or spent with a repair budget: a round count can waive advice, but
    it cannot make an empty report into evidence.
    """
    if not result.ran:
        return []  # a suite that never ran is each gate's own problem, reported there
    if str(result.problem or "").startswith(PRODUCT_DID_NOT_START):
        return []  # the product's failure, raised as its defect - not the suite's
    if not result.report.tests:
        return [
            f"The suite's runner ran and reported zero tests (exit {result.exit_code}, "
            f"`{result.command}`): nothing was proven. A runner that collects none of the "
            "suite's tests - a discovery pattern its runtime does not expand, a configuration "
            "that switches the suite off, a report written empty - exits without complaint. "
            "Zero tests is not a green suite: find what the runner stopped collecting and "
            "make it run the tests that are written."
            + _where_the_runner_looked(repo_root, result)
        ]
    if criteria(repo_root) and not any(junit.tags_in(test.name) for test in result.report.tests):
        return [
            f"The suite's runner ran {len(result.report.tests)} test(s) and not one of them names "
            "an acceptance criterion in its title (a title carries its criterion as its "
            "[AC-n] tag): tests that name no criterion prove no criterion, and every criterion "
            "reads \"untested\" whatever they show. Point each test at the criterion it checks."
        ]
    return [*tests_the_runner_never_ran(repo_root, result), *tests_the_runner_skipped(repo_root, result)]


#: A test declared skipped in the text, in the spellings of the runners that use titled tests:
#: `test.skip(`, `it.fixme(`, `describe.todo(` and `xit(`; group 2 is its title.
_WRITTEN_SKIPPED = re.compile(
    r"(?:\b(?:test|it|describe|scenario)(?:\.\w+)*\.(?:skip|fixme|todo)|\bx(?:it|test|describe))\(\s*" + suite_parts.TITLE)


def tests_the_runner_skipped(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Tests of a criterion the runner reports skipped, when written skipped or when no test failed.

    A skipped test still carries its criterion's name, so every count by name
    reads the criterion as tested. Measured on one run: a repair turned nine
    tests into `test.skip(...)` with empty bodies, the suite was locked, and
    each round charged those criteria to the product while nothing measured
    them. A test skipped after another failed is a runner skipping the rest of
    a serial group, and is named only when the text itself skips it.
    """
    if not result.ran or not result.report.found or not result.report.tests:
        return []
    skipped = [test for test in result.report.tests if test.outcome == "skipped" and junit.tags_in(test.name)]
    if not skipped:
        return []
    written: list[str] = []
    for path in suite_files(repo_root):
        try:
            written.extend(suite_parts.said(m.group(2)) for m in _WRITTEN_SKIPPED.finditer(path.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    nothing_failed = not any(test.outcome == "failed" for test in result.report.tests)
    # A criterion another of its tests ran for is tested; its stub left beside it proves nothing either way.
    # Measured on the same run: QA wrote the tests in a new file, left the stubs, and the review refused the
    # suite for the stubs alone until its rounds ran out.
    ran = {tag for test in result.report.tests if test.outcome != "skipped" for tag in junit.tags_in(test.name)}
    named: list[str] = []
    for test in skipped:
        untested = [tag for tag in junit.tags_in(test.name) if tag not in ran]
        if not untested or not (nothing_failed or any(name.split("\\", 1)[0] in test.name for name in written)):
            continue
        named.append(
            f"`{test.name}` is skipped: the runner reports it skipped, so it proves nothing about "
            f"{', '.join(untested)} whatever is built. A skipped test is no test - write its "
            "checks and let it run; it fails until the product does what it checks, which is how the suite "
            "starts. A criterion no automated test can check is deferred with its reason instead.")
    return named


def tests_that_need_what_they_never_made(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Locked tests that can pass only on a product that ships with data, by the pack's reader.

    Every test starts from an empty product. One that acts on something it
    never created fails on every product that meets its criterion, and each
    fix round spends itself on it. Judged on evidence the run has: the page
    the test failed on, the page as it first loads, and the pages the other
    tests failed on. See the JavaScript packs' `needs_what_it_never_made`.
    """
    found = contract.the_pack(repo_root)
    if found is None or found[0].needs_what_it_never_made is None or not result.shows:
        return []
    failures = []
    for test in result.report.tests:
        message = test.message or ""
        if test.outcome == "failed" and _PAGE_MARK in message:
            before, _, page = message.partition(_PAGE_MARK)
            failures.append((test.name, before, page))
    try:
        reasons = found[0].needs_what_it_never_made(failures, result.shows)
    except Exception:  # noqa: BLE001 - the failures stand as they are
        return []
    return [
        f"`{name}` can pass only on a product that already holds data: {why}. Every test "
        "starts from an empty product, so a test must first create, through the product as "
        "a user would, whatever it then acts on."
        for name, why in reasons.items()
    ]


#: An assertion call in a test: `.toBeVisible(`, `.not.toHaveText(`, `.notToHaveAttribute(`, `.not(`.
_ASSERTION_CALL = re.compile(r"\.((?:not[A-Z]|to[A-Z])[A-Za-z]*|not)\s*\(")


def _ends_an_expectation(text: str, at: int) -> bool:
    """Whether the `.toX(` at `at` is called on an `expect(...)`, not on an ordinary value.

    `toString`, `toUpperCase` and `toISOString` are the language's own; one
    run's suite built unique titles with `Math.random().toString(36)` in a
    helper, and was sent back three times and locked with "calls `toString`,
    which the installed test runner does not define" against four files.
    """
    start = text.rfind("expect", max(0, at - 2000), at)
    if start == -1:
        return False
    opening = text.find("(", start, at)
    if opening == -1:
        return False
    depth = 0
    for index in range(opening, at):
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if depth == 0:
                return bool(_ONLY_MODIFIERS.fullmatch(text[index + 1:at]))
    return False


#: What may stand between `expect(...)` and its matcher.
_ONLY_MODIFIERS = re.compile(r"\s*(?:\.\s*(?:not|resolves|rejects)\s*)*")


def assertions_that_do_not_exist(repo_root: str | Path) -> list[str]:
    """Where the suite calls an assertion its runner does not define, by the pack's reader.

    Such a test cannot pass whatever is built, and until the product exists it
    fails before reaching the call - so the run that locks the suite never
    sees it. Measured on one run: two locked tests called
    `expect(...).toBeUnchecked()`; once the product was built they failed with
    "toBeUnchecked is not a function", for ever.
    """
    found = contract.the_pack(repo_root)
    if found is None or found[0].assertion_names is None:
        return []
    pack, record = found
    known = pack.assertion_names(Path(repo_root) / str(record.get("project") or ""))
    if not known:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in _ASSERTION_CALL.finditer(text):
            if match.group(1) in known or not _ends_an_expectation(text, match.start()):
                continue
            line = text.count("\n", 0, match.start()) + 1
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line} calls `{match.group(1)}`, which the "
                "installed test runner does not define, so the test can never pass whatever is built. "
                "Use one it defines (for the opposite of a check, `not.` before it)."
            )
    return problems[:6]


def _page_checks(repo_root: str | Path) -> Any:
    """The pack whose page checks apply: this run's, or for a run with none a browser pack when its suite is one.

    Only a JavaScript browser suite takes a pack's patterns: they are written in that runner's calls.
    """
    found = contract.the_pack(repo_root)
    # A pack with its own page patterns decides; one without any - a setup derived from a proven replay, or a pack
    # for a stack with no page - borrows the browser pack's when the suite drives a browser. Measured on one run: a
    # replayed setup's derived pack kept every page check silent, and a hidden test by label timed out.
    if found is not None and (found[0].finds_by_name or found[0].locators_nobody_sees):
        return found[0]
    for path in suite_files(repo_root):
        try:
            if "@playwright/test" in path.read_text(encoding="utf-8", errors="replace"):
                from app.stacks import pack_named

                return pack_named("browser-javascript")
        except OSError:
            continue
    return None


#: A label lookup a failure names as matching several controls.
_NOT_EXACT_LABEL = re.compile(r"""getByLabel\(['"`]([^'"`]+)['"`]\) resolved to \d+ elements""")


#: How a brief says a record is shown, the role that means, and how a test finds it so.
_KINDS_OF_RECORD = (
    (re.compile(r"\b(?:items? of a list|list items?)\b", re.I), "an item of a list", "listitem",
     re.compile(r"""\b(?:getByRole|get_by_role)\s*\(\s*['"`]listitem['"`]|\blocator\s*\(\s*['"`][^'"`]*\bli\b""")),
    (re.compile(r"\b(?:rows? of a table|table rows?)\b", re.I), "a row of a table", "row",
     re.compile(r"""\b(?:getByRole|get_by_role)\s*\(\s*['"`]row['"`]|\blocator\s*\(\s*['"`][^'"`]*\btr\b""")),
)


def records_never_found_as_the_brief_shows_them(repo_root: str | Path, brief_text: str) -> list[str]:
    """Each kind of thing the brief shows records as - an item of a list, a row of a table - that no page test asks for.

    Measured on one run: the brief said each record is an item of a list, the product drew plain containers, and the
    suite, finding them by a class, passed while 5 of 8 hidden tests failed. Only a suite that drives a browser.
    """
    texts = []
    for path in suite_files(repo_root):
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    suite_text = "\n".join(texts)
    if "playwright" not in suite_text.lower():
        return []
    return [
        f"The brief shows records as {kind} and no test finds them so. A test that finds them another way, such as by a class, passes whatever the "
        f"product draws. Find each record by its role, `{role}`, in a test that reads it."
        for said, kind, role, asked in _KINDS_OF_RECORD
        if said.search(brief_text or "") and not asked.search(suite_text)
    ]


#: An output the brief writes out as a literal object: `prints {...}`, `answers 200 with {...}`, `returns {...}`.
_A_LITERAL_OUTPUT = re.compile(
    r"\b(?:prints?|outputs?|returns?|writes?|responds? with|answers?(?:\s+\d{3})?\s+with)\s+`(\{[^`]*\})`", re.I)
#: A key, quoted or bare, followed by a colon: `"top":`, `'words':`, `top:`.
_A_KEY = re.compile(r"""\s*["']?([A-Za-z_][\w-]*)["']?\s*:""")


def _top_level_keys(literal: str) -> frozenset[str]:
    """The keys at the first level of a literal object as written in prose or code; nested objects' keys left out."""
    depth, keys = 0, set()
    for i, ch in enumerate(literal):
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        if depth == 1 and ch in "{,":
            found = _A_KEY.match(literal, i + 1)
            if found:
                keys.add(found.group(1))
    return frozenset(keys)


def _held_whole(keys: frozenset[str], others: frozenset[str], suite_text: str) -> bool:
    """Whether some test holds an output to exactly `keys`: a whole-object comparison, a key-set comparison, or a
    check that one of the other form's keys is absent."""
    for other in others:
        o = re.escape(other)
        if re.search(rf"""["']{o}["']\s+not\s+in\b|not\.toHaveProperty\(\s*["']{o}["']|assertNotIn\(\s*["']{o}["']"""
                     rf"""|\.{o}\)\.toBeUndefined|\[["']{o}["']\]\)\.toBeUndefined""", suite_text):
            return True
    for compared in re.finditer(r"(?:==|toEqual\(|toStrictEqual\(|deepEqual\(|assertEqual\([^,]+,)\s*([\[{])", suite_text):
        start = compared.start(1)
        depth = 0
        for end in range(start, min(len(suite_text), start + 4000)):
            depth += suite_text[end] in "{[(" and 1 or 0
            depth -= suite_text[end] in "}])" and 1 or 0
            if depth == 0:
                break
        literal = suite_text[start:end + 1]
        if literal.startswith("{") and _top_level_keys(literal) == keys:
            return True
        if set(re.findall(r"""["']([A-Za-z_][\w-]*)["']""", literal)) == set(keys) and re.search(
                r"\b(?:set|sorted|keys|Object\.keys)\b", suite_text[max(0, start - 60):start]):
            return True
    return False


def outputs_held_only_in_part(repo_root: str | Path, brief_text: str) -> list[str]:
    """Each output the brief gives in place of another - two literal objects with no key in common, on one line - that
    no test holds to its whole form.

    Measured on three runs of one brief, each a false acceptance or one on its way: the brief said `--json` prints the
    counts, "or with `--top N` prints `{"top": [...]}`"; the locked test checked only that `top` was there, and a
    product printing the counts and the top words together passed it. A prompt rule to the writer and the reviewer
    (LF.845) did not reach the test; this reads it.
    """
    forms: list[tuple[frozenset[str], frozenset[str], str]] = []
    for line in (brief_text or "").splitlines():
        found = [(literal, _top_level_keys(literal)) for literal in _A_LITERAL_OUTPUT.findall(line)]
        found = [(literal, keys) for literal, keys in found if keys]
        for literal, keys in found:
            others = frozenset().union(*(k for l, k in found if l != literal and not (k & keys)))
            if others:
                forms.append((keys, others, literal))
    if not forms:
        return []
    texts = []
    for path in suite_files(repo_root):
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    suite_text = "\n".join(texts)
    findings = []
    for keys, others, literal in forms:
        if not any(re.search(rf"""["']{re.escape(key)}["']""", suite_text) for key in keys):
            continue  # its mode is not tested at all: coverage is another check's
        if _held_whole(keys, others, suite_text):
            continue
        shown = ", ".join(f"`{key}`" for key in sorted(others))
        findings.append(
            f"The brief gives `{literal}` as an output of its own, in place of another, and no test checks that it "
            f"holds nothing else: each test of it would pass even if the product also printed {shown}. Compare the "
            f"whole parsed output with that form, or check that {shown} is absent from it."
        )
    return findings


#: A criterion that speaks of whitespace as a kind of input.
_SPEAKS_OF_WHITESPACE = re.compile(r"\bwhite[\s-]?space\b", re.I)
#: Whitespace other than a plain space written in a test: an escaped or literal tab, line break or carriage return.
_WHITESPACE_BEYOND_A_SPACE = re.compile(r"\\[tnrfv]|\t|\\x0[9abcd]|\\u000[9abcd]", re.I)


def whitespace_tested_with_spaces_only(repo_root: str | Path) -> list[str]:
    """Each criterion that speaks of whitespace whose tests use no whitespace but a plain space.

    Measured on two runs of one brief: it said `title_case` leaves "the whitespace exactly as it was"; every locked
    test used spaces alone, a product splitting words on spaces only passed, and a hidden test with a tab failed. A
    prompt rule to the writer and the reviewer (LF.842) did not reach the second suite; this reads it.
    """
    try:
        speaking = [c for c in criteria(repo_root) if _SPEAKS_OF_WHITESPACE.search(c.text or "")]
        if not speaking:
            return []
        from app.acceptance.junit import tags_in

        bodies = _test_bodies(repo_root)
        findings = []
        for criterion in speaking:
            carrying = {name: body for name, body in bodies.items() if criterion.id in tags_in(name)}
            if not carrying or any(_WHITESPACE_BEYOND_A_SPACE.search(body) for body in carrying.values()):
                continue
            named = ", ".join(f"`{name}`" for name in sorted(carrying)[:4])
            findings.append(
                f"{criterion.id} speaks of whitespace, and its tests ({named}) use only spaces: a product that "
                "handles only the space passes them. Add a case with a tab and a line break, checked the same way."
            )
        return findings
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        return []


#: An expected string in a test: `== "..."`, `toBe('...')`, `toEqual("...")`, `assertEqual(x, "...")`.
_AN_EXPECTED_STRING = re.compile(r"""(?:==|\btoBe\(|\btoEqual\(|\btoStrictEqual\(|assertEqual\([^,\n]*,)\s*(?P<q>['"])(?P<text>(?:\\.|(?!(?P=q)).)*)(?P=q)""")
#: A word after a space starting with a capital, and one after a tab or line break starting with a small letter.
_CAPITAL_AFTER_A_SPACE = re.compile(r" [A-Z]")
_SMALL_AFTER_OTHER_WHITESPACE = re.compile(r"(?:\\[tnr]|[\t\n\r])+[a-z]")


def words_broken_only_at_spaces(repo_root: str | Path) -> list[str]:
    """Each test of a whitespace criterion that expects a word after a tab or line break left as it was, while words after
    spaces change: it holds the product to breaking words at spaces only.

    Measured on one run: the suite tested `title_case("hello world\t\nfoo") == "Hello World\t\nFoo"`; a dispute
    called it wrong, the rewrite expected `"...\t\nfoo"` - what a product splitting on spaces gives - the suite locked
    47 of 47, and the hidden test of a word after a tab failed. A word is a word whatever whitespace comes before it.
    """
    try:
        speaking = [c for c in criteria(repo_root) if _SPEAKS_OF_WHITESPACE.search(c.text or "")]
        if not speaking:
            return []
        from app.acceptance.junit import tags_in

        bodies = _test_bodies(repo_root)
        findings = []
        for criterion in speaking:
            for name, body in sorted(bodies.items()):
                if criterion.id not in tags_in(name):
                    continue
                for match in _AN_EXPECTED_STRING.finditer(body):
                    text = match.group("text")
                    if _CAPITAL_AFTER_A_SPACE.search(text) and _SMALL_AFTER_OTHER_WHITESPACE.search(text):
                        findings.append(
                            f"`{name}` ({criterion.id}) expects {match.group(0).split(match.group('q'), 1)[0].strip()} "
                            f"{match.group('q')}{text}{match.group('q')}: words after spaces change but a word after a "
                            "tab or line break is left as it was, so it passes only a product that breaks words at spaces. "
                            "A word after any whitespace is a word: expect it changed the same way."
                        )
                        break
        return findings
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        return []


#: What makes each kind of record in a page's sources, in markup, a script or a template: `<li>`, `createElement('li')`,
#: `role="listitem"`; `<tr>`, `insertRow(`, `role="row"`.
#: A role given in a script as well as in markup: `setAttribute('role', 'listitem')`, `el.role = 'listitem'`,
#: `{ role: 'listitem' }`. Measured on one run: a page set its records' role with `setAttribute`, the check saw no list
#: item, and a right page's sprint was planned again three times.
_MADE_BY = {
    "listitem": re.compile(r"""<li\b|['"`]li['"`]|role['"`]?\s*[=:,]\s*['"`]listitem['"`]""", re.I),
    "row": re.compile(r"""<tr\b|['"`]tr['"`]|\binsertRow\s*\(|role['"`]?\s*[=:,]\s*['"`]row['"`]""", re.I),
}
#: Sources a page is made from.
_PAGE_SOURCES = frozenset({".html", ".htm", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".py",
                           ".jinja", ".j2", ".erb", ".ejs", ".hbs", ".php", ".rb", ".go", ".cs", ".java"})
#: Folders whose files are no part of the page.
_NOT_THE_PAGE_S = NOT_THE_PRODUCT | {"test-results", "dist", "build", "coverage", ".harness", "playwright-report"}


def records_the_page_never_makes(repo_root: str | Path, brief_text: str) -> list[str]:
    """Each kind of record the brief shows - an item of a list, a row of a table - that nothing in the page's sources makes.

    Measured on one run: the brief said each record is an item of a list, the page drew plain containers, the suite
    found them by a class, and the finding that said so was still open when the suite was locked at its round cap. The
    suite passed 25 of 25 and 5 of 8 hidden tests failed. This reads the product, not the tests, so a lenient suite
    cannot hide it. Only for a product with a page.
    """
    kinds = [(kind, role) for said, kind, role, _ in _KINDS_OF_RECORD if said.search(brief_text or "")]
    where = location(repo_root)
    project = Path(repo_root) / where[0] if where else None
    if not kinds or project is None or not project.is_dir():
        return []
    suite_dir = directory(repo_root)
    texts: list[str] = []
    has_a_page = False
    for path in files_under(project, _NOT_THE_PAGE_S):
        if not path.is_file() or path.suffix.lower() not in _PAGE_SOURCES:
            continue
        relative = path.relative_to(project)
        if _NOT_THE_PAGE_S & set(relative.parts) or (suite_dir is not None and suite_dir in path.parents):
            continue
        if any(part in {"tests", "test", "e2e", "e2e-tests", "__tests__", "spec"} for part in relative.parts[:-1]):
            continue
        if re.match(r"(?:test_|.*[._-](?:test|spec)\.)", path.name, re.I):
            continue
        has_a_page = has_a_page or path.suffix.lower() in {".html", ".htm", ".vue", ".svelte", ".jsx", ".tsx"}
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace")[:400_000])
        except OSError:
            continue
    if not has_a_page:
        return []
    sources = "\n".join(texts)
    return [
        f"The brief shows each record as {kind}, and nothing in the page's sources makes one: no element, script or "
        f"template creates the `{role}` the brief describes. Draw each record as {kind}, so a person, a screen reader "
        "and a test find it by its role."
        for kind, role in kinds
        if not _MADE_BY[role].search(sources)
    ]


def locators_nobody_sees(repo_root: str | Path) -> list[str]:
    """Where the suite finds a control by something no person sees, by the pack's patterns.

    The suite is the definition of done, and it is only as strict as the way it
    finds things. Measured on one run: QA found a field the brief called
    "labelled" by its placeholder, the product gave it a placeholder and no
    label, the locked suite passed - and three of the benchmark's hidden tests,
    which find the field by its label, failed. A product a person (or a screen
    reader) cannot use the way the brief says passed its own definition of done.

    Every line, once per file. Naming only the first let QA fix that line and
    hear of the next one a round later: one run's suite was sent back for
    line 16 of a file and then for line 21 of the same file, and spent the
    rounds it had on a fault it could have fixed in one.
    """
    pack = _page_checks(repo_root)
    if pack is None or not pack.locators_nobody_sees:
        return []
    patterns = [re.compile(pattern) for pattern in pack.locators_nobody_sees]
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = sorted({text.count("\n", 0, match.start()) + 1
                       for pattern in patterns for match in pattern.finditer(text)})
        if not hits:
            continue
        snippet = text.splitlines()[hits[0] - 1].strip()[:160]
        where = ", ".join(str(line) for line in hits[:12]) + (" ..." if len(hits) > 12 else "")
        problems.append(
            f"`{path.relative_to(root).as_posix()}` finds a control by something no person sees "
            f"on line(s) {where} (`{snippet}`). Find each by the label or name the brief gives it, "
            "exactly; where the brief gives none, by its role and the name a person reads."
        )
    return problems[:6]


def locators_that_do_not_exist(repo_root: str | Path) -> list[str]:
    """Where the suite calls locator methods the test runner does not define.

    Acceptance tests run before anything is built and fail before reaching
    the call - so the run that locks the suite never sees it. Once the product
    is built and the page loads, the test fails with "is not a function".
    Measured on one run: tests called locator methods from another test library
    instead of the runner's defined locator methods, locking a suite no product
    could ever pass.
    """
    found = contract.the_pack(repo_root)
    if found is None or not found[0].locators_that_do_not_exist:
        return []
    patterns = [re.compile(pattern) for pattern in found[0].locators_that_do_not_exist]
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # A pattern with a `call` group reports that group - the use - not the whole span it matched.
        def _at(match: re.Match) -> int:
            return match.start("call") if "call" in match.re.groupindex else match.start()

        def _called(match: re.Match) -> str:
            return match.group("call") if "call" in match.re.groupindex else match.group(0).split("(")[0]

        hits = sorted({text.count("\n", 0, _at(match)) + 1
                       for pattern in patterns for match in pattern.finditer(text)})
        if not hits:
            continue
        lines = text.splitlines()
        snippet = lines[hits[0] - 1].strip()[:160]
        where = ", ".join(str(line) for line in hits[:8]) + (" ..." if len(hits) > 8 else "")
        called = sorted({" ".join(_called(m).split()) for p in patterns for m in p.finditer(text)})
        called_str = ", ".join(f"`{c}`" for c in called[:3])
        problems.append(
            f"`{path.relative_to(root).as_posix()}` calls {called_str}, which the test runner does not "
            f"define, on line(s) {where} (`{snippet}`). Use a locator method defined by the project's "
            "test framework; a locator is not a list - `await locator.all()` gives one."
        )
    return problems[:6]


def locators_that_pick_one(repo_root: str | Path) -> list[str]:
    """Where the suite acts on whichever of several matching controls comes first.

    A locator that matches two controls refuses to act, which is how a test
    notices a page that shows one control twice. Measured on one run: every
    filter was pressed through a selector handed to the page, which acts on the
    first match; the product drew each filter twice, the locked suite passed,
    and the benchmark's hidden test that finds the filter by its name failed on
    "resolved to 2 elements".
    """
    found = contract.the_pack(repo_root)
    if found is None or not found[0].locators_that_pick_one:
        return []
    patterns = [re.compile(pattern) for pattern in found[0].locators_that_pick_one]
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        hits = sorted({text.count("\n", 0, match.start()) + 1
                       for pattern in patterns for match in pattern.finditer(text)})
        if not hits:
            continue
        snippet = lines[hits[0] - 1].strip()[:160]
        where = ", ".join(str(line) for line in hits[:8]) + (" ..." if len(hits) > 8 else "")
        problems.append(
            f"`{path.relative_to(root).as_posix()}` acts on whichever match comes first, on "
            f"line(s) {where} (`{snippet}`), so a page that shows the same control twice still "
            "passes. Find each control with a locator that refuses more than one match - by the "
            "label or name the brief gives it - and act on that locator."
        )
    return problems[:6]


def locators_that_contradict_their_assertions(repo_root: str | Path) -> list[str]:
    """Where a test finds something by a text and then asserts it does not show that text.

    It can pass only on a page that keeps the text hidden in what it finds. See
    the pack's `contradicting_locators`. Measured on one run: a fix stage did
    exactly that for the locked suite, and the customer's check failed on it.
    """
    found = contract.the_pack(repo_root)
    if found is None or found[0].contradicting_locators is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, name, said in found[0].contradicting_locators(text)[:3]:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line} asserts that what `{name}` finds "
                f"does not show \"{said}\", but `{name}` finds it by showing \"{said}\": it matches "
                "only while that text is still somewhere in it, so the test can pass only on a page "
                "that keeps the old text hidden. Find the item again by the text it shows now."
            )
    return problems[:6]


def lists_of_texts_on_one_element(repo_root: str | Path) -> list[str]:
    """Where a test asserts a list of texts, in array form, on a locator that finds one element. See the pack's
    `lists_on_one_element`: the array form compares one entry with each element found, so it never passes."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].lists_on_one_element is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, locator in found[0].lists_on_one_element(text)[:3]:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line} asserts a list of texts, in array form, on "
                f"`{locator}`, which finds one element (the same file asserts a single text on it). The array form "
                "compares one entry with each element the locator finds, in order, so it can never pass, however "
                "right the page is. Assert each text on that element on its own."
            )
    return problems[:6]


#: What a regular expression literal reads as other than itself.
_REGEX_SPECIAL = re.compile(r"[.*+?^${}()|\[\]\\/]")


def absences_a_longer_text_also_meets(repo_root: str | Path) -> list[str]:
    """Where a test expects a locator gone that also finds a longer text it expects shown. See the pack's
    `absences_a_longer_text_meets`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].absences_a_longer_text_meets is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, said, longer in list(found[0].absences_a_longer_text_meets(text))[:3]:
            pattern = _REGEX_SPECIAL.sub(lambda special: "\\" + special.group(0), said)
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line} expects what is found by the text \"{said}\" to be "
                f"absent, while the same test, with no step between, expects what shows \"{longer}\" to be there. "
                "A string given as `hasText`, to `getByText`, or as a role's `name` without `exact: true` is matched "
                f"ignoring case and as part of the text, so that locator also matches what shows \"{longer}\": the "
                "absence can never hold, whatever the product does. Make it match only "
                f"\"{said}\": `getByText('{said}', {{ exact: true }})` (inside a record, "
                f"`filter({{ has: page.getByText('{said}', {{ exact: true }}) }})`), or a regular expression with "
                f"anchors, `/^{pattern}$/`, which matches an element whose whole text is exactly that. "
                "This is about the test, not the product."
            )
    return problems[:6]


def picks_of_their_own_records_that_miss_one(repo_root: str | Path) -> list[str]:
    """Where a test picks its own records out of a list by a piece of text fewer of the values it made hold than the
    count it asserts. See the pack's `own_records_a_pick_misses`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].own_records_a_pick_misses is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, pick, field, expected, kept, missed, marker in list(found[0].own_records_a_pick_misses(text))[:3]:
            shown = ", ".join(f'"{value}"' for value in list(missed)[:4])
            how = next((said for word, said in (("startsWith", "starts with"), ("endsWith", "ends with"),
                                                (" === ", "equals")) if word in pick), "holds")
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line} keeps the records it made whose `{field}` passes "
                f'"{pick}" and expects {expected} of them, but of the values it gave `{field}` only {kept} can pass: '
                f"{shown} never {how} what it picks by, with \"{marker}\" the same value throughout. The count can "
                f"never be {expected}, whatever the product does. Pick the test's own "
                f"records by a marker every one of them carries whole, such as \"{marker}\" itself "
                f'("{pick.split(".", 1)[0]}.{field}.includes({marker})"), not by a piece of one record\'s name. '
                "This is about the test, not the product."
            )
    return problems[:6]


def filters_that_also_match_another_of_their_own_records(repo_root: str | Path) -> list[str]:
    """Where a page test narrows a locator by a text two records it made hold, and uses it where one element must be
    found. See the pack's `own_records_a_text_filter_matches` (LF.1614)."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].own_records_a_text_filter_matches is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, given, other, field in list(found[0].own_records_a_text_filter_matches(text))[:3]:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line} narrows a locator by the text {given}, and the same "
                f"test made another record whose `{field}` is {other}, which holds that text. A string given as "
                "`hasText`, to `getByText` or as a role's `name` without `exact: true` is matched ignoring case and as "
                "part of the text, so the locator finds both records' items, and the runner refuses every use of it "
                "that needs one element (\"strict mode violation\"), whatever the product does. Narrow by what only "
                f"that record shows whole - `filter({{ has: page.getByText({given}, {{ exact: true }}) }})`, or by the "
                "link or name it alone has with `exact: true` - and use that locator for every look inside the item. "
                "This is about the test, not the product."
            )
    return problems[:6]


def tests_whose_text_found_several_of_their_own_records(repo_root: str | Path, result: Any) -> list[str]:
    """Failed tests the runner refused because the text a locator was narrowed by found two records the test writes.
    See the pack's `several_of_its_own_records_matched` (LF.1615). Never raises."""
    try:
        found = contract.the_pack(repo_root)
        if found is None or found[0].several_of_its_own_records_matched is None or result is None:
            return []
        from app.acceptance.sprint_scope import _declared_with_bodies

        bodies = [(title, body) for _, title, body in _declared_with_bodies(repo_root)]
        problems = []
        for test in getattr(getattr(result, "report", None), "tests", None) or ():
            if test.outcome != "failed":
                continue
            name = str(test.name)
            body = next((body for title, body in bodies if _fails(title, [name])), "")
            matched = found[0].several_of_its_own_records_matched(str(test.message or ""), body) if body else None
            if matched is None:
                continue
            text, shown = matched
            problems.append(
                f"`{name}` narrows a locator by the text \"{text}\", and the page it failed on lists "
                + ", ".join(f'"{item}"' for item in shown[:4])
                + " - records this test writes itself, each holding that text. Matched ignoring case and as part of "
                "the text, the locator found them all, and the runner refused the step that needs one element (\"strict "
                "mode violation\"): no product that lists every record can pass it. Narrow by what only one record "
                "shows whole (`exact: true`, or `filter({ has: ... })` on its own link or name). This is about the "
                "test, not the product."
            )
        return list(dict.fromkeys(problems))[:6]
    except Exception:  # noqa: BLE001 - a check that cannot read the run finds nothing
        logger.debug("Could not read which locators found several of a test's own records", exc_info=True)
        return []


#: An assertion that the page shows a text, not one that counts what a locator finds.
_SHOWS_A_TEXT = re.compile(r"\.\s*(?:toBeVisible|toBeAttached|toHaveText|toContainText)\s*\(")


def counts_of_every_record_on_a_shared_page(repo_root: str | Path, result: Any = None) -> list[str]:
    """Where a page test asserts an exact number of every item listed on the page, or of every record the page counts,
    on a suite whose tests share one service and other tests make records. See the pack's
    `counts_of_every_listed_record`.

    Until the lock, the shape. Once the suite is locked and measured, a test is named only when it failed and its
    failure shows other tests' records were counted - more than it expected, or a record another test writes on the
    page it failed on (LF.2018): a failure that shows neither is the product's to answer for.
    """
    from app.acceptance.requests import shares_one_service  # noqa: PLC0415 - requests imports this module

    found = contract.the_pack(repo_root)
    if found is None or found[0].counts_of_every_listed_record is None or not shares_one_service(repo_root):
        return []
    failures = _the_failures_measured(repo_root, result) if is_locked(repo_root) else None
    root = Path(repo_root)
    texts: dict[Path, str] = {}
    for path in suite_files(repo_root):
        try:
            texts[path] = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    problems = []
    for path, text in texts.items():
        others = "\n".join(other for elsewhere, other in texts.items() if elsewhere != path)
        counted = found[0].counts_of_every_listed_record(text, others, failures) if failures is not None else \
            found[0].counts_of_every_listed_record(text, others)
        for line, title, assertion, number in list(counted)[:3]:
            if _SHOWS_A_TEXT.search(assertion):
                problems.append(
                    f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` expects the whole page to show "
                    f"{number} (`{assertion}`), a number of records counted over everything the service holds. The "
                    "suite runs against one service, started once and never emptied between tests, and other tests "
                    "save records to it, so the page counts theirs as well and the number is never only this test's, "
                    "whatever the product does. Read the number the page shows before the test's own change and "
                    "expect it to move by exactly what the test did (`before + 1`; unchanged after a refused save), "
                    "or check this test's own records where they are listed. Keep what it checks: only which records "
                    "it counts changes. This is about the test, not the product."
                )
                continue
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` asserts that the page lists exactly "
                f"{number} item(s) in all (`{assertion}`), counting every record on the list. The suite runs against "
                "one service, started once and never emptied between tests, and other tests save records to it, so "
                f"their records are listed too and the number can never be {number}, whatever the product does. "
                "Count only the test's own records - filter the list by a marker only they carry "
                "(`.filter({ hasText: marker })`, the marker made at run time), or compare with a count taken before "
                "the test's own action (`before + 1`). This is about the test, not the product."
            )
    return problems[:6]


#: Where a page snapshot shows records listed: an item of a list, a row of a table, an article.
_RECORDS_LISTED = re.compile(r"^\s*- (?:listitem|row|article)\b", re.M)


def _the_failures_measured(repo_root: str | Path, result: Any) -> dict[str, str] | None:
    """{test name: message} of each failed test in `result`, else in the suite's last saved measurement; None when
    nothing was measured."""
    if result is not None:
        report = getattr(result, "report", None)
        tests = list(getattr(report, "tests", None) or ())
        if not getattr(result, "ran", False) or not tests:
            return None
        return {str(t.name): str(t.message or "") for t in tests if t.outcome == "failed"}
    saved = last_result(repo_root) or {}
    tests = [test for group in ("criteria", "change_requests") for entry in (saved.get(group) or {}).values()
             for test in (entry.get("tests") or [])]
    if not saved.get("ran") or not tests:
        return None
    return {str(t.get("name") or ""): str(t.get("message") or "") for t in tests if t.get("outcome") == "failed"}


def tests_that_wait_for_an_empty_store(repo_root: str | Path, result: Any = None) -> list[str]:
    """Where a page test expects what the page shows with no records at all, on a suite whose tests share one service
    and other tests make records. See the pack's `waits_for_an_empty_store`.

    Until the lock, the shape. Once the suite is locked and measured, a test is named only when it failed and the page
    it failed on - where its failure carries one - listed records: a page that listed none and still lacked the words
    is the product's to answer for. Measured on one full-stack run: such a test was locked, its failure went to two
    fixers as a page defect, and the dispute that called it wrong came after the run could reclassify no more tests.
    """
    from app.acceptance.requests import shares_one_service  # noqa: PLC0415 - requests imports this module

    found = contract.the_pack(repo_root)
    if found is None or found[0].waits_for_an_empty_store is None or not shares_one_service(repo_root):
        return []
    failures = _the_failures_measured(repo_root, result) if is_locked(repo_root) else None
    root = Path(repo_root)
    texts: dict[Path, str] = {}
    for path in suite_files(repo_root):
        try:
            texts[path] = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    problems = []
    for path, text in texts.items():
        others = "\n".join(other for elsewhere, other in texts.items() if elsewhere != path)
        for line, title, words in list(found[0].waits_for_an_empty_store(text, others))[:3]:
            seen = ""
            if failures is not None:
                messages = [message for name, message in failures.items() if _fails(title, [name])]
                pages = [message.split(_PAGE_MARK, 1)[1] for message in messages if _PAGE_MARK in message]
                if not messages or (pages and not any(_RECORDS_LISTED.search(page) for page in pages)):
                    continue
                if pages:
                    seen = " The page it failed on listed records this test never made."
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` expects the page to show \"{words}\" - "
                "what it shows when there are no records at all - but the test removes nothing first. The suite runs "
                "against one service, started once and never emptied between tests, and other tests save records to "
                "it, so the page lists theirs and never shows those words, whatever the product does." + seen + " Make "
                "the state the test asserts in the test itself: remove every record the service lists, through the "
                "product, before it opens the page, and keep what it asserts - a comment that says so removes "
                "nothing. This is about the test, not the product."
            )
    return problems[:6]


#: How a finding of `items_found_again_after_an_action` ends: what it is, and what it is not.
ADVICE_ONLY = "This is advice about the test: it does not show that the test cannot pass."


def items_found_again_after_an_action(repo_root: str | Path) -> list[str]:
    """Where a test looks inside an item again by the text it found it by, after an action inside it. See the pack's
    `found_again_after_an_action`. Advice for the QA lead and a dispute; never one of `tests_that_cannot_pass`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].found_again_after_an_action is None:
        return []
    root = Path(repo_root)
    advice = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, said in list(found[0].found_again_after_an_action(text))[:3]:
            advice.append(
                f"`{path.relative_to(root).as_posix()}` line {line} looks inside the item it found by the text "
                f"\"{said}\" after an action inside that item. After the action the item may no longer show \"{said}\" - "
                "for example when it swaps that text for a field whose value holds it, and a field's value is not "
                "text - and the locator then matches nothing. Find the item again by a stable role and name, by a "
                f"test id or by its position, or hold it by something the action leaves in place. {ADVICE_ONLY}"
            )
    return advice[:6]


def answers_read_without_their_status(repo_root: str | Path) -> list[str]:
    """For each suite file where the last measurement's failure was a field read off nothing the product's answer gave
    (see `tests_that_broke_themselves`), one piece of advice naming every test of the file that reads the product's
    answer without first asserting its status. Advice for the QA lead and a dispute; never one of
    `tests_that_cannot_pass`.

    The failure is the product's, so it reopens nothing; but those tests hide a refused request behind "Cannot read
    properties of null", and repaired one at a time each repair moves the same failure on to the next test - measured
    on one run, four passes of the suite's writers, one test each. Named together, one repair of the file covers all.
    """
    saved = last_result(repo_root)
    failed = [(str(test.get("name") or "").strip(), str(test.get("message") or ""))
              for group in ("criteria", "change_requests") for entry in (saved.get(group) or {}).values()
              for test in (entry.get("tests") or []) if test.get("outcome") == "failed"]
    if not failed:
        return []
    files = _the_tests_files(repo_root)
    root = Path(repo_root)
    advice = []
    for path in sorted({files[name] for name, _ in failed if name in files}):
        readers = _NOTHING_FROM_THE_PRODUCT.get(path.suffix.lower())
        if readers is None:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        here = [(name, message.split(_PAGE_MARK, 1)[0].split(_SERVICE_ERRORS_MARK, 1)[0])
                for name, message in failed if files.get(name) == path]
        if not any(readers[0](text, name, said) for name, said in here):
            continue
        unchecked = list(readers[1](text))
        if not unchecked:
            continue
        advice.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {', '.join(str(line) for line, _ in unchecked)} "
            f"({', '.join(f'`{title}`' for _, title in unchecked[:12])}) read fields of the product's answer - through "
            "`.json()` or a helper of the file that gives null when the answer is not OK - without first asserting "
            "the answer's status. A test of this file failed that way because the product refused its request: that "
            "is the product's to fix, not the test's. But each of these hides such a refusal behind \"Cannot read "
            "properties of null\" instead of naming the status the product gave; if the suite is repaired for any "
            "reason, assert the status (for example `expect(response.status()).toBe(200)`) before reading the body "
            f"in every one of them, in one repair of the file. {ADVICE_ONLY}"
        )
    return advice[:6]


def locators_by_a_name_the_role_never_has(repo_root: str | Path) -> list[str]:
    """Where the suite finds something by a name its role never takes from what it shows.

    Such a locator matches nothing on a page that shows exactly what the brief
    asks, so the test can never pass. See the pack's `locators_by_a_missing_name`.
    """
    found = contract.the_pack(repo_root)
    if found is None or not found[0].locators_by_a_missing_name:
        return []
    patterns = [re.compile(pattern) for pattern in found[0].locators_by_a_missing_name]
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = sorted({text.count("\n", 0, match.start()) + 1
                       for pattern in patterns for match in pattern.finditer(text)})
        if not hits:
            continue
        snippet = text.splitlines()[hits[0] - 1].strip()[:160]
        where = ", ".join(str(line) for line in hits[:12])
        problems.append(
            f"`{path.relative_to(root).as_posix()}` finds an element by a name its role never "
            f"takes from what it shows, on line(s) {where} (`{snippet}`): the locator matches "
            "nothing on a page that shows that text, so the test can never pass. Find it by "
            "its role and filter it by the text it shows."
        )
    return problems[:6]


def tests_that_never_open_the_page(repo_root: str | Path) -> list[str]:
    """Tests that act on the page with nothing that opens it. See the pack's `opens_no_page`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].opens_no_page is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, title in list(found[0].opens_no_page(text))[:4]:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` acts on the page and "
                "nothing opens it - every test starts on a blank page, so it can never pass. Open "
                "the page first, in the test or in a `beforeEach`."
            )
    return problems[:6]


def tests_that_access_storage_before_opening_the_page(repo_root: str | Path) -> list[str]:
    """Tests or helpers that access storage before opening the page. See the pack's `storage_before_page_open`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].storage_before_page_open is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, storage_name, context in list(found[0].storage_before_page_open(text))[:4]:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: {context} accesses `{storage_name}` "
                "before opening the page with `goto`. Every test starts on a blank page, where storage access "
                "throws a browser SecurityError and an address starting with `/` reaches nothing. Navigate with "
                "`await page.goto('/')` first, or make records with the `request` fixture."
            )
    return problems[:6]


def page_assertions_without_await(repo_root: str | Path) -> list[str]:
    """Each suite file with Playwright page assertions written without `await`, as one problem per file.

    A page assertion waits and returns a promise. Measured on one run: dozens unawaited in one suite - each passes a
    product that fails it, or fails detached at a line the test never reached - and two fixers chased that failure.
    """
    from app.stacks.packs import _javascript

    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = _javascript.unawaited_page_assertions(text)
        if lines:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line(s) {', '.join(map(str, lines[:200]))} assert on the page "
                "without `await`. A page assertion waits for the page and returns a promise: unawaited, the test does "
                "not wait for it, so it passes a product that fails it or fails at a line it never reached. Put "
                "`await` before each `expect(...)` of the page."
            )
    return problems[:6]


def tests_that_expect_what_they_never_gave(repo_root: str | Path) -> list[str]:
    """Tests that look for a value they made and never gave the product. See the pack's `expects_what_it_never_gave`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].expects_what_it_never_gave is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, title, value in list(found[0].expects_what_it_never_gave(text))[:4]:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` looks for `{value}`, a "
                "value the test made itself and never gave the product - it is not entered, sent or "
                "passed on before it is looked for - so no product can show it and the test can never "
                "pass. Give the product the value first, as a user would, or look for one it was given."
            )
    return problems[:6]


#: Words a criterion uses when it does state an order.
_STATES_AN_ORDER = re.compile(
    r"\b(?:order|ordered|orders|first|last|top|bottom|newest|oldest|latest|earliest|recent|"
    r"sort|sorted|sorts|chronological|ascending|descending|before|after|above|below|sequence|position)\b",
    re.I,
)


def tests_that_assert_an_unstated_order(repo_root: str | Path) -> list[str]:
    """Tests that assert what two places of a list show when no criterion they carry states an order.

    Measured on one run: the locked list test expected the newest item first and
    the locked removal test expected the oldest first; neither criterion said
    anything about order, and each fix that made one pass broke the other. A
    test that holds the product to an order the criteria leave open is a
    contradiction waiting for its partner. See the pack's `positions_it_asserts`.
    """
    found = contract.the_pack(repo_root)
    if found is None or found[0].positions_it_asserts is None:
        return []
    texts = {c.id: c.text for c in criteria(repo_root)}
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, title, positions in found[0].positions_it_asserts(text):
            carried = junit.tags_in(title)
            if _STATES_AN_ORDER.search(" ".join(texts.get(item, "") for item in carried)):
                continue
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` checks what "
                f"{len(positions)} places of a list show - an order - but "
                f"{', '.join(carried) or 'no criterion it carries'} states none. Another test may "
                "expect another order from the same steps, and no product can pass both. Check that "
                "each one is there, not where it is."
            )
    return problems[:6]


#: A sentence of the brief about narrowing what a view shows.
_A_FILTERING_SENTENCE = re.compile(r"[^.\n]*\bfilter[^.\n]*", re.I)
#: A state-changing step on the page: ticking, unticking, typing and confirming, or a further press.
_A_CHANGING_STEP = re.compile(r"\.(?:check|uncheck|setChecked|press|click|fill|dblclick)\s*\(")
_AN_ASSERTION = re.compile(r"\bexpect(?:\.soft|\.poll)?\s*\(")


def views_never_acted_within(repo_root: str | Path, brief_text: str) -> list[str]:
    """The narrowing views the brief names that no browser test acts within, as one problem.

    Measured on two runs: the brief named filters "All", "Active" and "Completed"; the suite tested each filter and the
    action that changes an item's state, but never the action while a narrowing filter was on. The product left a
    completed item in the Active view and a hidden test of exactly that failed both times. A prompt rule asking for the
    test was on and did not make the writers write it, so the locked suite is checked. Choosing another filter is not
    an action within the view.
    """
    quoted: list[str] = []
    for sentence in _A_FILTERING_SENTENCE.findall(brief_text or ""):
        quoted += re.findall(r'"([^"\n]{1,40})"', sentence)
    every = list(dict.fromkeys(quoted))
    narrowing = [n for n in every if n.strip().lower() not in ("all", "show all")]
    if not narrowing:
        return []
    texts = []
    for path in suite_files(repo_root):
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    suite_text = "\n".join(texts)
    if "playwright" not in suite_text.lower():
        return []

    def a_filter(names: list[str]) -> str:
        alternatives = "|".join(re.escape(n) for n in names)
        return (r"""(?:getByRole\s*\(\s*['"]button['"]\s*,\s*\{\s*name\s*:\s*(?:['"`]|/\^?)(?:""" + alternatives
                + r""")|getByText\s*\(\s*['"`](?:""" + alternatives + r""")['"`])""")

    any_filter, a_narrowing_one = re.compile(a_filter(every)), re.compile(a_filter(narrowing))
    starts = [m.start() for m in _A_TEST_DECLARED.finditer(suite_text)]
    for begin, end in zip(starts, starts[1:] + [len(suite_text)]):
        body = suite_text[begin:end]
        # A filter's locator kept in a name and clicked later is clicked all the same.
        held = {m.group(1): bool(a_narrowing_one.match(body, m.end()))
                for m in re.finditer(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:await\s+)?page\.", body)
                if any_filter.match(body, m.end())}
        filter_clicks: list[tuple[int, int, bool]] = []
        for m in re.finditer(r"\.click\s*\(", body):
            before = body[max(0, m.start() - 160):m.start()]
            direct = list(any_filter.finditer(before))
            name = re.search(r"([A-Za-z_$][\w$]*)\s*$", before)
            # `getByRole('button', { name: 'Active' }).click()`: the locator and its click in one statement.
            if direct and ";" not in before[direct[-1].end():] and before.rstrip().endswith(")"):
                filter_clicks.append((m.start(), m.end(), bool(a_narrowing_one.match(before, direct[-1].start()))))
                continue
            if name and name.group(1) in held:
                filter_clicks.append((m.start(), m.end(), held[name.group(1)]))
        # A view narrowed by typing into a field the brief names: `getByLabel('Filter by tag').fill('work')`. Measured on
        # one run: the check knew only views chosen by pressing a control and called a right suite incomplete.
        for m in re.finditer(r"\.fill\s*\(\s*([^)]*)\)", body):
            before = body[max(0, m.start() - 200):m.start()]
            statement = before[before.rfind(";") + 1:]
            named = [n for n in every if re.search(r"""['"`]""" + re.escape(n) + r"""['"`]""", statement)]
            if named:
                cleared = bool(re.fullmatch(r"""\s*(?:''|""|``)\s*""", m.group(1)))
                filter_clicks.append((m.start(), m.end(), not cleared and any(n in narrowing for n in named)))
        filter_clicks.sort()
        is_a_filter_click = {start for start, _, _ in filter_clicks}
        for start, stop, narrows in filter_clicks:
            if not narrows:
                continue
            for step in _A_CHANGING_STEP.finditer(body, stop):
                if step.start() in is_a_filter_click:
                    break  # another view was chosen first
                if _AN_ASSERTION.search(body, step.end()):
                    return []
                break
    shown = ", ".join(f'"{n}"' for n in narrowing[:4])
    return [
        f"The brief narrows what the page shows ({shown}), and no test takes an action while such a view is on. A "
        "test of each view and a test of the action apart pass a product that leaves the wrong thing showing when the "
        f"two meet. Add a test that chooses a narrowing view, {_an_action_the_brief_offers(brief_text)} an item in it, "
        "and checks what that view shows afterward."
    ]


#: Actions on one item a brief may offer, in the words a finding uses for them.
_ITEM_ACTIONS = (
    (re.compile(r"\b(?:delet|remov)", re.I), "removes"),
    (re.compile(r"\b(?:complet|mark(?:s|ed|ing)?\b|done\b|toggl)", re.I), "marks"),
    (re.compile(r"\b(?:edit|renam|updat)", re.I), "edits"),
    (re.compile(r"\barchiv", re.I), "archives"),
)


def _an_action_the_brief_offers(brief_text: str) -> str:
    """The item actions the brief names, as a verb phrase; a neutral phrase when it names none.

    Measured over 23 runs: on briefs offering only adding and removing, the finding asked for a test that "changes an
    item", which no such brief offers; writers left it open for three rounds or more in 6 runs, and one invented an edit
    the brief never had, which a dispute then reopened.
    """
    found = [verb for pattern, verb in _ITEM_ACTIONS if pattern.search(brief_text or "")]
    if not found:
        return "takes an action the brief offers on"
    return (" or ".join(found)) + " (only what the brief offers)"


def controls_never_found_by_name(repo_root: str | Path, brief_text: str) -> list[str]:
    """Each control the brief names that no test finds by that name, as one problem.

    Measured on one run: the brief gave every item a box labelled "Done", the
    product gave it no label, and the locked suite - which found the box by a
    class - passed; the benchmark's hidden tests, which find it by "Done",
    failed twice. A suite that never asks for a name cannot tell a product that
    gave it from one that did not.
    """
    from app.analysis.interface_checks import controls_the_brief_names

    pack = _page_checks(repo_root)
    if pack is None or not pack.finds_by_name:
        return []
    names = controls_the_brief_names(brief_text)
    if not names:
        return []
    texts = []
    for path in suite_files(repo_root):
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    if not texts:
        return []
    suite_text = "\n".join(texts)
    missing = [
        name for name in names
        if not any(
            re.search(template.replace("{name}", re.escape(name)), suite_text)
            for template in pack.finds_by_name
        )
    ]
    loose = [
        name for name in names
        if name not in missing and _longer_names(name, names)
        and re.search(r"""\bgetByLabel\s*\(\s*['"`]""" + re.escape(name) + r"""['"`]\s*\)""", suite_text)
    ]
    problems = [
        f'A test asks for the label "{name}" without `exact: true`, which also matches '
        + ", ".join(f'"{other}"' for other in _longer_names(name, names))
        + ", so no product the brief describes can pass it. Find it with `{ exact: true }`."
        for name in loose
    ]
    # A role lookup by a name the brief gives, without `exact: true`, matches any control whose name contains it.
    # Measured on one run: `getByRole('button', { name: 'Delete' })` passed a product naming each "Delete <title>",
    # and the hidden test finding exactly "Delete" timed out - a false acceptance.
    by_part = [
        name for name in names
        if name not in missing and re.search(
            r"""\bgetByRole\s*\(\s*['"`]\w+['"`]\s*,\s*\{(?![^{}]*\bexact\s*:\s*true)[^{}]*\bname\s*:\s*['"`]"""
            + re.escape(name) + r"""['"`][^{}]*\}""", suite_text)
    ]
    problems += [
        f'A test finds "{name}" by its role and that name without `exact: true`, which matches any control whose name '
        f'only contains "{name}" - one named "{name} and more" passes it, so a product that names it otherwise does '
        f'too. Find it with `{{ name: \'{name}\', exact: true }}`.'
        for name in by_part
    ]
    if not missing:
        return problems
    return [
        *problems,
        "The brief names these controls and no test finds any of them by that name: "
        + ", ".join(f'"{name}"' for name in missing)
        + ". A test that finds a control another way passes whatever the product calls it - "
        "or when it gives it no name at all. Find each by the exact name the brief gives it, "
        "in a test that uses it."
    ]


#: The most tests one such finding names.
MOST_TESTS_NAMED = 6
#: How the release's gap opens when the locked suite still does so; it blocks (`completion_verdict` lists no such note).
HELD_TO_A_STEP_AT_RELEASE = "The locked suite holds a control the brief names to a step the brief never names: "


def controls_held_to_a_step_the_brief_never_names(repo_root: str | Path, brief_text: str) -> list[str]:
    """Each control the brief says does something whose tests press, straight after it, a control the brief never
    names, as one problem per pair (LF.2024).

    Measured on one run: the brief said each item has a control, by its name, that removes it; the specification added a
    prompt to confirm, and every locked test pressed the named control, checked only that the prompt's two controls
    showed, and pressed one of them. The suite was green; the named control alone removed nothing, and the hidden test of
    exactly that failed - a silent loss. A product that does what the brief says on the named control never shows the
    prompt, so such a test cannot pass on it. Straight after means: between the two presses, nothing but checks of controls the
    brief never names - nothing typed, no reload, no check of a record or of the named control's effect.
    """
    from app.analysis.interface_checks import controls_the_brief_gives_an_effect, names_the_brief_quotes

    effects = controls_the_brief_gives_an_effect(brief_text)
    if not effects:
        return []
    try:
        pack = _page_checks(repo_root)
    except Exception:  # noqa: BLE001 - a pack this check cannot read raises no finding, and never stops a release
        logger.debug("Could not read the pack's page checks", exc_info=True)
        return []
    reader = getattr(pack, "page_steps", None) if pack is not None else None
    if reader is None:
        return []
    named = names_the_brief_quotes(brief_text)

    def unnamed(name: str) -> bool:
        return bool(name.strip()) and " ".join(name.split()).casefold() not in named

    said = {" ".join(name.split()).casefold(): (name, sentence) for name, sentence in effects}
    pairs: dict[tuple[str, str], list[str]] = {}
    for path in suite_files(repo_root):
        try:
            tests = reader(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001 - a file this reader cannot follow is no finding, and never stops a release
            logger.debug("Could not read the steps of %s", path, exc_info=True)
            continue
        for _, title, steps in tests:
            for index, (_, kind, name, *_) in enumerate(steps):
                key = " ".join(name.split()).casefold()
                if kind != "press" or key not in said:
                    continue
                # A press after a field was emptied, since the last press, tries a refusal: what the brief says the
                # control does need not happen, and what comes up then is the product's own way out of it.
                last = max((i for i in range(index) if steps[i][1] == "press"), default=-1)
                if any(step[1] == "empty" for step in steps[last + 1:index]):
                    continue
                after = index + 1
                while after < len(steps) and steps[after][1] == "expect" and unnamed(steps[after][2]):
                    after += 1
                if after < len(steps) and steps[after][1] == "press" and unnamed(steps[after][2]):
                    titles = pairs.setdefault((key, steps[after][2]), [])
                    if title not in titles:
                        titles.append(title)
    problems = []
    for (key, then), titles in pairs.items():
        name, sentence = said[key]
        shown = ", ".join(f"`{title}`" for title in titles[:MOST_TESTS_NAMED])
        more = f" and {len(titles) - MOST_TESTS_NAMED} more" if len(titles) > MOST_TESTS_NAMED else ""
        problems.append(
            f'The brief says: "{sentence}" {shown}{more} press "{then}", which the brief never names, straight after '
            f'"{name}", with nothing checked between but the controls that came up. That holds "{name}" to a step the '
            f'brief does not ask for: a product where "{name}" alone does what the brief says never shows "{then}" and '
            f'fails these tests, and one that asks for the extra step passes them. Press "{name}" and check what the '
            "brief says it does, with no other control pressed between; leave out what the brief never asks for."
        )
    return problems


#: How the release's gap opens when the locked suite still does so; it blocks (`completion_verdict` lists no such note).
STEPPED_AT_RELEASE = "The locked suite moves a thing the brief lets move freely through one stepping control: "


def values_reached_by_stepping_one_control(repo_root: str | Path, brief_text: str) -> list[str]:
    """Each control whose name says none of the values the brief lets a thing move freely between, and whose tests
    reach two or more of those values by pressing it again with nothing typed or chosen between, as one problem per
    control (LF.2063).

    Measured on one run, a silent loss: the brief said a book moves from any of its three statuses to any other; the
    specification made one control that steps through them in a fixed order, and every locked test pressed it once,
    twice or three times and checked the status it landed on. The suite was green over 5 criteria; a person cannot set
    a status directly, going back from "reading" passes through "finished", and 6 of 10 hidden tests failed. A product
    where each value is chosen by a control or choice that says it has no such control, so these tests cannot pass on
    it. Only the brief's quoted values, three or more, are read; a control the brief names is its own to keep.
    """
    from app.analysis.interface_checks import a_value_said, names_the_brief_quotes, values_the_brief_lets_move_freely

    values, sentence = values_the_brief_lets_move_freely(brief_text)
    if not values:
        return []
    try:
        pack = _page_checks(repo_root)
    except Exception:  # noqa: BLE001 - a pack this check cannot read raises no finding, and never stops a release
        logger.debug("Could not read the pack's page checks", exc_info=True)
        return []
    reader = getattr(pack, "page_steps", None) if pack is not None else None
    if reader is None:
        return []
    named = names_the_brief_quotes(brief_text)
    reached: dict[str, tuple[str, list[str], list[str]]] = {}
    for path in suite_files(repo_root):
        try:
            tests = reader(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001 - a file this reader cannot follow is no finding, and never stops a release
            logger.debug("Could not read the steps of %s", path, exc_info=True)
            continue
        for _, title, steps in tests:
            for index, step in enumerate(steps):
                kind, name = step[1], step[2]
                key = " ".join(name.split()).casefold()
                if kind != "press" or not key or key in named or a_value_said(name, values):
                    continue
                # Something typed or chosen since the last press chose the value; the press only kept it.
                last = max((i for i in range(index) if steps[i][1] == "press"), default=-1)
                if last < 0 or any(s[1] in ("other", "empty") for s in steps[last + 1:index]):
                    continue
                after = index + 1
                while after < len(steps) and steps[after][1] == "expect":
                    value = a_value_said(steps[after][3] if len(steps[after]) > 3 else "", values)
                    if value:
                        _, landed, titles = reached.setdefault(key, (name, [], []))
                        if value not in landed:
                            landed.append(value)
                        if title not in titles:
                            titles.append(title)
                        break
                    after += 1
    problems = []
    for name, landed, titles in reached.values():
        if len(landed) < 2:
            continue
        shown = ", ".join(f"`{title}`" for title in titles[:MOST_TESTS_NAMED])
        more = f" and {len(titles) - MOST_TESTS_NAMED} more" if len(titles) > MOST_TESTS_NAMED else ""
        reach = ", ".join(f'"{value}"' for value in landed)
        problems.append(
            f'The brief says: "{sentence}" {shown}{more} reach {reach} by pressing "{name}" again and again, with '
            f"nothing chosen between: one control that steps through the values in a fixed order. That holds the "
            f"product to the steps, not to what the brief lets a person do: from some value another is reached only "
            f'through the ones between, and a product where each value is chosen directly has no "{name}" and fails '
            "these tests. Move the thing to each value with a control or a choice that says that value - from each of "
            "the others, back as well as on - and check it shows that value."
        )
    return problems


def tests_with_module_system_mismatch(repo_root: str | Path) -> list[str]:
    """Suite files that use a module system their runtime will not load them as. See the pack's `module_system_mismatch`.

    Such a file throws as it loads, before any of its tests runs - so before
    anything is built it fails exactly as an unbuilt product makes it fail, and
    the suite would be locked with it.
    """
    found = contract.the_pack(repo_root)
    where = location(repo_root)
    if found is None or found[0].module_system_mismatch is None or where is None:
        return []
    project_root = Path(repo_root) / where[0]
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, why in list(found[0].module_system_mismatch(project_root, path, text))[:1]:
            problems.append(f"`{path.relative_to(root).as_posix()}` line {line} {why}")
    return problems[:6]


def tests_with_unawaited_async_helpers(repo_root: str | Path) -> list[str]:
    """Where the suite uses one of its async helpers without awaiting it. See the pack's `unawaited_helpers`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].unawaited_helpers is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line, helper in list(found[0].unawaited_helpers(text))[:4]:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: async helper `{helper}` is called "
                f"without `await`. An async function returns a Promise; await the result before using "
                f"it (e.g. `await {helper}(...)`)."
            )
    return problems[:6]


def locators_with_invalid_name_option(repo_root: str | Path) -> list[str]:
    """Where the suite passes a locator an option it ignores. See the pack's `locators_with_an_ignored_option`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].locators_with_an_ignored_option is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = list(found[0].locators_with_an_ignored_option(text))
        if not hits:
            continue
        lines = text.splitlines()
        snippet = lines[hits[0] - 1].strip()[:160] if 0 < hits[0] <= len(lines) else ""
        where = ", ".join(str(line) for line in hits[:8]) + (" ..." if len(hits) > 8 else "")
        problems.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {where} (`{snippet}`) calls "
            "`locator(..., { name: ... })`. `locator()` does not accept a name option; "
            "use `getByRole('role', { name: '...' })` or `locator('...', { hasText: '...' })` instead."
        )
    return problems[:6]


#: A sentence of a criterion that gives each record a named control: `Each has a button named "Delete"`.
_EACH_HAS = re.compile(r"\beach\b[^.\n]*", re.I)


def whole_page_lookups_of_a_per_record_control(repo_root: str | Path) -> list[str]:
    """Tests asking the whole page for a control every record has. See the pack's `whole_page_lookups`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].whole_page_lookups is None:
        return []
    per_record = sorted({name for c in criteria(repo_root) for sentence in _EACH_HAS.findall(str(c.text))
                         for name in re.findall(r'"([^"]+)"', sentence)})
    if not per_record:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = list(found[0].whole_page_lookups(text, per_record))
        if not hits:
            continue
        lines = text.splitlines()
        named = next((n for n in per_record if n in lines[hits[0] - 1]), per_record[0]) if 0 < hits[0] <= len(lines) else per_record[0]
        where = ", ".join(str(line) for line in hits[:8]) + (" ..." if len(hits) > 8 else "")
        problems.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {where} ask the whole page for \"{named}\", and the brief gives "
            "one to each record: once the page holds more than one, the lookup matches several and the runner refuses "
            f"it. Find the record first, then the \"{named}\" inside it."
        )
    return problems[:6]


def locators_matching_a_pattern_as_text(repo_root: str | Path) -> list[str]:
    """Where the suite gives a locator a pattern as plain text. See the pack's `locators_matching_a_pattern_as_text`."""
    found = contract.the_pack(repo_root)
    if found is None or found[0].locators_matching_a_pattern_as_text is None:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = list(found[0].locators_matching_a_pattern_as_text(text))
        if not hits:
            continue
        lines = text.splitlines()
        snippet = lines[hits[0] - 1].strip()[:160] if 0 < hits[0] <= len(lines) else ""
        where = ", ".join(str(line) for line in hits[:8]) + (" ..." if len(hits) > 8 else "")
        problems.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {where} (`{snippet}`) give a locator `^` or `$` inside a "
            "string. A string is matched as text, so it looks for those characters and finds nothing: a test acting "
            "on it can never pass, and one expecting it hidden passes whatever the page shows. Write the pattern as "
            "a regular expression (`/^B$/`), or give the plain text."
        )
    return problems[:6]


#: A key of a `fetch`-style options object, which Playwright's `request` fixture does not read.
_BODY_KEY = re.compile(r"\bbody\s*:")
_FETCH_STYLE_SIBLING = re.compile(r"\b(?:method|headers)\s*:")
_JSON_KEY = re.compile(r"\bjson\s*:")
#: The text just before an options object handed straight to the fixture: `request.post('/x', ` and the like.
_OPTIONS_OF_A_FIXTURE_CALL = re.compile(
    r"\brequest\s*\.\s*(?:post|put|patch|delete|fetch|get|head)\s*\((?:[^;{}]|\$\{[^}]*\})*,\s*$"
)
#: The text just before an options object handed to a helper that is given the fixture: `fetchJSON(request, '/x', `.
_OPTIONS_OF_A_CALL_GIVEN_THE_FIXTURE = re.compile(
    r"\b[A-Za-z_$][\w$]*\s*\(\s*request\s*,(?:[^;{}]|\$\{[^}]*\})*,\s*$"
)
_USES_THE_REQUEST_FIXTURE = re.compile(r"\brequest\s*\.\s*(?:post|put|patch|delete|fetch|get|head)\s*\(")


def _the_start_of_the_object_around(text: str, at: int) -> int:
    """Where the object literal that holds position `at` opens, or -1."""
    depth = 0
    for i in range(at, -1, -1):
        ch = text[i]
        if ch == "}":
            depth += 1
        elif ch == "{":
            if depth == 0:
                return i
            depth -= 1
    return -1


def _the_object_around(text: str, at: int) -> str:
    """The object literal `{ ... }` that holds position `at`, or ""."""
    start = _the_start_of_the_object_around(text, at)
    if start < 0:
        return ""
    depth = 0
    for j in range(start, min(len(text), start + 4_000)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[start:j + 1]
    return ""


#: An assignment of a response: from the `request` fixture (group 2 "request") or a plain `fetch(` (group 2 "fetch").
_A_RESPONSE_ASSIGNED = re.compile(
    r"\b(?:const|let|var)?\s*(\w+)\s*=\s*await\s+(?:(request)\s*\.\s*(?:post|put|patch|delete|fetch|get|head)\s*\(|(?<![.\w])(fetch)\s*\()"
)


def _the_kind_assigned(text: str, name: str, at: int) -> str:
    """"request" or "fetch": what the last assignment of `name` before position `at` called; "" when none.

    Measured on one run: one spec named a fixture response `getResp` in one test and a `fetch` response `getResp`
    in another, and a file-wide reading of the name sent QA to repair the right one. The last assignment of any kind
    counts: measured on one run, a test's `const res = await createNote(...)` kept the kind of the `res` inside that
    helper, and its right `res.body.title` was called a fixture response.
    """
    last = None
    for last in re.finditer(rf"(?<![.\w$]){re.escape(name)}\s*=(?![=>])", text[:at]):
        pass
    response = _A_RESPONSE_ASSIGNED.match(text, last.start()) if last else None
    return (response.group(2) or response.group(3) or "") if response else ""


#: Corrected lines quoted with a finding, at most.
MOST_CORRECTED_LINES = 4


def _the_lines_corrected(text: str, lines: list[int], correct: Any) -> str:
    """` Each line as it should read: ...` for the lines a check names, or "" (deep review B8).

    Measured on one run: told what was wrong with two tests, QA's repair fixed one reading and kept the other, and the
    suite's repairs were spent. A check that knows the exact correction hands it over.
    """
    source = text.splitlines()
    pairs = []
    for number in lines[:MOST_CORRECTED_LINES]:
        if 0 < number <= len(source):
            before = source[number - 1].strip()
            after = correct(before)
            if after and after != before:
                pairs.append(f"line {number}: `{before[:160]}` -> `{after[:160]}`")
    return (" Each line as it should read - " + "; ".join(pairs) + ".") if pairs else ""


def _within_a_comment(text: str, at: int) -> bool:
    """Whether position `at` of JavaScript source is inside a `//` or `/* */` comment (strings are not told apart)."""
    line_start = text.rfind("\n", 0, at) + 1
    if "//" in text[line_start:at] and not re.search(r"https?:$", text[line_start:at].split("//")[0]):
        return True
    return text.rfind("/*", 0, at) > text.rfind("*/", 0, at)


def requests_with_a_fetch_body(repo_root: str | Path) -> list[str]:
    """Tests that hand Playwright's `request` fixture a `fetch`-style `body:`, which it does not read.

    Measured on two runs of a small model: every write in the locked suite was `request.fetch(url, { method: 'POST',
    headers: {...}, body: JSON.stringify(note) })` - Playwright's request API takes `data`, so the service received no
    body and answered 400; the whole suite was red on a product that passed every hidden test, and the run was stopped
    as failed after the fixers were spent on it. The misuse is found by its shape: an object literal with a `body:` and a
    `method:` or `headers:` beside it, in a file that calls the `request` fixture.
    """
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not _USES_THE_REQUEST_FIXTURE.search(text):
            continue
        lines: list[int] = []
        as_json: list[int] = []
        for match in _BODY_KEY.finditer(text):
            if _within_a_comment(text, match.start()):
                # Measured on one run: "Playwright's request fixture does not read a `body:` option, so we reach the
                # service directly" above a correct `fetch(...)` call was read as the misuse, and the locked suite
                # was reopened for a test that passed.
                continue
            literal = _the_object_around(text, match.start())
            opening = _the_start_of_the_object_around(text, match.start())
            # Not a plain `fetch(` call's options: `body:` is how `fetch` is given one.
            if opening >= 0 and _OPTIONS_OF_A_FETCH_CALL.search(text[max(0, opening - 300):opening]):
                continue
            # Only the options handed straight to the fixture: a table's row `{ method, path, body }`, sent later as
            # `data: row.body`, is how a right table-driven suite reads (deep review, acceptance A5).
            before = text[max(0, opening - 300):opening] if opening >= 0 else ""
            if not (_OPTIONS_OF_A_FIXTURE_CALL.search(before) or _OPTIONS_OF_A_CALL_GIVEN_THE_FIXTURE.search(before)):
                continue
            if literal and _FETCH_STYLE_SIBLING.search(literal):
                lines.append(text.count("\n", 0, match.start()) + 1)
        # `json:` is `route.fulfill`'s option, not the request fixture's: `request.post(path, { json: note })`
        # sends no body either. Measured on a small-model run: QA rewrote a working `data:` as `json:`.
        for match in _JSON_KEY.finditer(text):
            opening = text.rfind("{", 0, match.start())
            if opening >= 0 and not text[opening + 1:match.start()].strip() and _OPTIONS_OF_A_FIXTURE_CALL.search(
                text[max(0, opening - 300):opening]
            ):
                as_json.append(text.count("\n", 0, match.start()) + 1)
        named = "`json:`" if as_json and not lines else "`body:` in fetch-style options"
        lines = sorted(set(lines + as_json))
        if not lines:
            continue
        where = ", ".join(str(n) for n in lines[:8]) + (" ..." if len(lines) > 8 else "")
        problems.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {where}: a request body is passed as {named}, "
            "which Playwright's `request` fixture does not read - the service receives no body "
            "and answers 400, on every product (a `json:` option is not read either; only `route.fulfill` has one). "
            "Send it as `data: { ... }` (`request.post(path, { data: note })`); `headers` may stay, `method` is the "
            "function's name."
        )
    return problems[:6]


#: A response the `request` fixture returned: `const res = await request.post(...)`.
_A_FIXTURE_RESPONSE = re.compile(
    r"\b(?:const|let|var)\s+(\w+)\s*=\s*await\s+request\s*\.\s*(?:post|put|patch|delete|fetch|get|head)\s*\("
)
#: What Playwright's response has as methods; read without the call each is a function, never the value.
_RESPONSE_METHODS = ("status", "ok", "statusText", "headers")


def responses_read_without_the_call(repo_root: str | Path) -> list[str]:
    """Tests that read the `request` fixture's `status`, `ok`, `statusText` or `headers` as a property.

    Measured on a small-model run: `expect(response.status).toBe(201)` beside `expect(resp.status()).toBe(200)` in the
    same file. On Playwright's response these are methods, so the assertion compares a function with 201 and fails on
    every product - a red test charged to the product. Found by its shape: a name assigned from `await request.<verb>(`
    read as `<name>.status` with no call after it.
    """
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        names = sorted(set(_A_FIXTURE_RESPONSE.findall(text)))
        if not names:
            continue
        uncalled = re.compile(
            rf"\b(?:{'|'.join(map(re.escape, names))})\s*\.\s*(?:{'|'.join(_RESPONSE_METHODS)})\b(?!\s*\()"
        )
        lines = sorted({
            text.count("\n", 0, match.start()) + 1 for match in uncalled.finditer(text)
            if _the_kind_assigned(text, match.group(0).split(".")[0].strip(), match.start()) == "request"
        })
        # `.body` read as the parsed answer: measured on one run, `created.body.id` was `undefined`, the next request
        # went to `/notes/undefined` and answered 400, and two attempts of fixes went on a test no product passes.
        as_the_body = re.compile(rf"\b({'|'.join(map(re.escape, names))})\s*\.\s*body\b(?=\s*[.\[])")
        body_lines = sorted({
            text.count("\n", 0, match.start()) + 1 for match in as_the_body.finditer(text)
            if _the_kind_assigned(text, match.group(1), match.start()) == "request"
        })
        if body_lines:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line(s) {', '.join(map(str, body_lines[:8]))}: a response "
                "from the `request` fixture is read as `.body.<field>`. On Playwright's response `body()` is a method "
                "that gives the raw bytes, so `.body.id` is `undefined` on every product and every request built "
                "from it fails. Read the parsed answer: `(await res.json()).id`, or `const data = await res.json()`."
                + _the_lines_corrected(text, body_lines, lambda line: as_the_body.sub(lambda m: f"(await {m.group(1)}.json())", line))
            )
        if not lines:
            continue
        where = ", ".join(str(n) for n in lines[:8]) + (" ..." if len(lines) > 8 else "")
        problems.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {where}: a response from the `request` fixture is read as "
            "`.status`, `.ok`, `.statusText` or `.headers` without calling it. On Playwright's response these are "
            "methods, so the assertion compares a function and fails on every product. Call it: `res.status()`."
            + _the_lines_corrected(text, lines, lambda line: uncalled.sub(lambda m: m.group(0) + "()", line))
        )
    return problems[:6]


#: `request.newContext(` or `test.request.newContext(`: a context made from the name `request`.
_A_NEW_CONTEXT = re.compile(r"\b((?:test\s*\.\s*)?request)\s*\.\s*newContext\s*\(")
#: `request` imported from Playwright as the module's API (`import { request } ...`), not taken as the fixture.
_REQUEST_IMPORTED = re.compile(
    r"""(?:import\s*\{[^}]*\brequest\b(?!\s+as\b)[^}]*\}\s*from|\{[^}]*\brequest\b(?!\s*:)[^}]*\}\s*=\s*require\s*\()\s*['"]@playwright/test['"]"""
)
#: A test body that takes the `request` fixture: `async ({ request }) =>` or `async ({ page, request }) =>`.
_TAKES_THE_FIXTURE = re.compile(r"async\s*\(\s*\{[^}]*\brequest\b[^}]*\}")


def contexts_made_from_the_fixture(repo_root: str | Path) -> list[str]:
    """Tests that call `newContext` on the `request` fixture, which has no such method.

    Measured on five runs: every one in a restart test, reaching the second service through
    `request.newContext({ baseURL: second.baseURL })` (once `test.request.newContext`). `newContext` belongs to the
    `request` the module exports, not to the fixture a test is given, so the call throws "is not a function" on every
    product. It throws only once the first service has run, after the review that locks the suite, so the suite was
    reopened after the first draft. Found by its shape: the call inside a test that takes the fixture, or in a file
    that never imports `request` from Playwright.
    """
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        imported = bool(_REQUEST_IMPORTED.search(text))
        lines = []
        for match in _A_NEW_CONTEXT.finditer(text):
            opened = [m for m in re.finditer(r"\btest(?:\.\w+)?\s*\(", text[: match.start()])]
            body_start = opened[-1].start() if opened else 0
            takes_it = bool(_TAKES_THE_FIXTURE.search(text, body_start, match.start()))
            if "." in match.group(1) or takes_it or not imported:
                lines.append(text.count("\n", 0, match.start()) + 1)
        if not lines:
            continue
        lines = sorted(set(lines))
        problems.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {', '.join(map(str, lines[:8]))}: `newContext` is called "
            "on the `request` fixture, which has no such method, so the test throws \"is not a function\" on every "
            "product. The fixture already reaches any address: send each request to the full URL, "
            "`await request.get(second.baseURL + '/items')`, and drop the new context."
        )
    return problems[:6]


#: A plain `fetch(` call - not the fixture's `request.fetch(` - with the text up to its options object.
_OPTIONS_OF_A_FETCH_CALL = re.compile(r"(?<![.\w])fetch\s*\((?:[^;{}]|\$\{[^}]*\})*,\s*$")
_DATA_KEY = re.compile(r"\bdata\s*:")
#: A response `fetch` returned: `const res = await fetch(...)`.
_A_FETCH_RESPONSE = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*await\s+fetch\s*\(")
#: On a `fetch` response these are values, not methods: called, each throws "is not a function".
_FETCH_RESPONSE_VALUES = ("status", "ok", "statusText")


def fetch_calls_written_like_the_fixture(repo_root: str | Path) -> list[str]:
    """Tests that call `fetch` the way Playwright's `request` fixture is called: a `data:` body, or `res.status()`.

    The mirror of `requests_with_a_fetch_body` and `responses_read_without_the_call`. Measured on two runs of a
    small model, in the test that restarts the service and so calls `fetch` itself: one passed its body as
    `data: {...}`, which `fetch` does not send - the product answered 400 - and one called `res.status()`, a number on
    a `fetch` response. Each was found only after the suite was locked, spent its repairs, and its criteria shipped
    unproven.
    """
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        shown = path.relative_to(root).as_posix()
        as_data = []
        for match in _DATA_KEY.finditer(text):
            opening = text.rfind("{", 0, match.start())
            literal = _the_object_around(text, match.start())
            # Its own keys only: a note sent as `data: { title, body }` has a `body:` of its own.
            own = literal[1:-1]
            while re.search(r"\{[^{}]*\}", own):
                own = re.sub(r"\{[^{}]*\}", "", own)
            if opening >= 0 and literal and not _BODY_KEY.search(own) and _OPTIONS_OF_A_FETCH_CALL.search(
                text[max(0, opening - 300):opening]
            ):
                as_data.append(text.count("\n", 0, match.start()) + 1)
        if as_data:
            problems.append(
                f"`{shown}` line(s) {', '.join(map(str, sorted(set(as_data))[:8]))}: a `fetch` call passes its body as "
                "`data:`, which only Playwright's `request` fixture reads - `fetch` sends no body, and the service "
                "answers 400 on every product. With `fetch`, send `body: JSON.stringify(...)` with a "
                "`'Content-Type': 'application/json'` header."
            )
        names = sorted(set(_A_FETCH_RESPONSE.findall(text)))
        if names:
            called = re.compile(
                rf"\b(?:{'|'.join(map(re.escape, names))})\s*\.\s*(?:{'|'.join(_FETCH_RESPONSE_VALUES)})\s*\("
            )
            lines = sorted({
                text.count("\n", 0, m.start()) + 1 for m in called.finditer(text)
                if _the_kind_assigned(text, m.group(0).split(".")[0].strip(), m.start()) == "fetch"
            })
            if lines:
                problems.append(
                    f"`{shown}` line(s) {', '.join(map(str, lines[:8]))}: a `fetch` response's `status`, `ok` or "
                    "`statusText` is called like a method. On a `fetch` response these are values, so the call throws "
                    "on every product. Read it without the call: `res.status`."
                    + _the_lines_corrected(text, lines, lambda line: re.sub(called.pattern + r"\s*\)", lambda m: m.group(0)[:m.group(0).rindex("(")].rstrip(), line))
                )
    return problems[:6]


#: `request.baseURL`: Playwright's request fixture has no such property.
_THE_FIXTURE_S_BASEURL = re.compile(r"\brequest\s*\.\s*baseURL\b")
#: The server's `PORT` read in the test process, which the suite never gives it.
_THE_SERVER_S_PORT = re.compile(r"\bprocess\s*\.\s*env\s*\.\s*PORT\b|\bprocess\s*\.\s*env\s*\[\s*['\"]PORT['\"]\s*\]")


def reads_of_what_the_test_does_not_have(repo_root: str | Path) -> list[str]:
    """Tests that read `request.baseURL`, or the server's `PORT` in the test process: each is never what it means.

    Measured on one run: both AC-15 tests read `request.baseURL` - `undefined`, the fixture has no such property - and
    one compared it with `process.env.PORT ?? '3000'`; the suite gives `PORT` only to the server it starts. Both failed
    on every product and went to the product's fixers. Only in a suite run by a pack's runner configuration, which
    starts the server with `PORT` and hands the tests `baseURL`.
    """
    if contract.the_pack(repo_root) is None:
        return []
    root = Path(repo_root)
    problems: list[str] = []
    from app.acceptance.files_tests_run import files_tests_run

    # Never the server script the suite's configuration starts: that one is right to read `PORT` (LF.2479).
    for path in files_tests_run(root, suite_files(repo_root), lambda text: bool(_A_TEST_STARTS.search(text)),
                                _files_they_import):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        shown = path.relative_to(root).as_posix()
        for pattern, why in (
            (_THE_FIXTURE_S_BASEURL,
             "reads `request.baseURL`, which Playwright's `request` fixture does not have - it is `undefined` on every "
             "product. The address the suite reaches is the test's `baseURL` argument: `async ({ request, baseURL }) "
             "=>`."),
            (_THE_SERVER_S_PORT,
             "reads `process.env.PORT` in the test. The suite gives `PORT` only to the server it starts, so the test "
             "never has it and compares with its own fallback. The address, port included, is the test's `baseURL` "
             "argument."),
        ):
            lines = sorted({text.count("\n", 0, m.start()) + 1 for m in pattern.finditer(text)
                            if not _within_a_comment(text, m.start())})
            if lines:
                corrected = (_the_lines_corrected(text, lines, lambda line: _THE_FIXTURE_S_BASEURL.sub("baseURL", line))
                             if pattern is _THE_FIXTURE_S_BASEURL else "")
                problems.append(f"`{shown}` line(s) {', '.join(map(str, lines[:8]))}: the test {why}{corrected}")
        # The server's data directory, read in the test: measured on one run, a restart test started a service on
        # `process.env.DATA_DIR` to read what it wrote through `request`; the suite gives that variable only to the
        # server, so the service started on a fresh folder and read nothing on every product.
        variable = str(getattr((contract.the_pack(repo_root) or (None,))[0], "data_dir_env", "") or "")
        if variable:
            reads = re.compile(rf"\bprocess\s*\.\s*env\s*(?:\.\s*{re.escape(variable)}\b|\[\s*['\"]{re.escape(variable)}['\"]\s*\])")
            lines = sorted({text.count("\n", 0, m.start()) + 1 for m in reads.finditer(text)
                            if not _within_a_comment(text, m.start())})
            if lines:
                problems.append(
                    f"`{shown}` line(s) {', '.join(map(str, lines[:8]))}: the test reads `process.env.{variable}`. The "
                    f"suite gives `{variable}` only to the server it starts, so the test never has it and a service "
                    "started on it begins on a fresh folder. A restart test writes through the service it started "
                    "itself and restarts on that service's `dataDir`: `const first = await startService(); ... "
                    "await startService({ dataDir: first.dataDir })`."
                )
    return problems[:6]


#: An assertion that a response's content type is JSON.
_ASSERTS_JSON_CONTENT = re.compile(r"content-type['\"`]?\s*\]?[\s\S]{0,160}?(?:application/)?json", re.I)
#: A content type a test sends, not one it reads: a request's own `headers: {...}` (and `extraHTTPHeaders`), a headers
#: object made to send, or a `.set('Content-Type', ...)` on a request. Per-role audit 2026-11-20: the header a create
#: sent was taken as an assertion on the DELETE's 204, and the same finding came back seven rounds running.
_A_HEADER_SENT = re.compile(
    r"(?:headers\s*[:=]|setExtraHTTPHeaders\s*\(|new\s+Headers\s*\()\s*\{[^{}]*\}"
    r"|\.\s*set\s*\(\s*['\"`]content-type['\"`]\s*,\s*['\"`][^'\"`]*['\"`]\s*\)",
    re.I,
)
#: A DELETE request: the fixture's call, or a table entry a loop sends.
_A_DELETE_CALL = re.compile(r"\.delete\s*\(")
_A_DELETE_ENTRY = re.compile(r"method\s*:\s*['\"`]delete['\"`]", re.I)
#: The answer whose headers a test reads, and a name given a DELETE's answer.
_HEADERS_READ_OF = re.compile(r"\b([A-Za-z_$][\w$]*)\s*\.\s*headers\s*\(")
_A_DELETE_S_ANSWER = re.compile(r"\b([A-Za-z_$][\w$]*)\s*=\s*await\s+[\w$.]+\.delete\s*\(")
#: Where a test is declared.
_A_TEST_CALL = re.compile(r"\btest\s*\(")


def _inside_a_loop_over_a_delete(text: str, start: int) -> bool:
    """Whether the test declared at `start` sits inside a `for` loop whose entries, declared before it, include a DELETE.

    The loop must enclose the test - its brace still open where the test starts: measured in the deep review
    (acceptance A6), a `for (` inside the previous test's body counted, and a right JSON check was flagged.
    """
    header = text.rfind("for (", max(0, start - 300), start)
    if header < 0:
        return False
    between = text[header:start]
    return between.count("{") > between.count("}") and bool(_A_DELETE_ENTRY.search(text[:header]))


def _asserted_to_answer_with_an_error(block: str, name: str) -> bool:
    """Whether the test asserts the answer `name` has a 4xx or 5xx status, and no success one."""
    codes = [int(code) for code in re.findall(
        rf"\b{re.escape(name)}\s*\.\s*status\s*\(\s*\)\s*\)\s*\.\s*(?:toBe|toEqual)\s*\(\s*(\d{{3}})\s*\)", block)]
    return bool(codes) and all(code >= 400 for code in codes)


def tests_that_want_json_from_a_204(repo_root: str | Path, contract_lines: Sequence[str] = ()) -> list[str]:
    """Tests asserting a JSON content type on a DELETE the interface contract answers with 204 only (no body).

    Measured on one run (hidden 5/9): a test looped over every endpoint, the DELETE included, asserting `content-type`
    contains `application/json`; the contract said `DELETE /notes/{id} -> 204 or 404`, and every fix that made delete
    right broke the test and was reverted, eight times. `contract_lines`: the specification's, before the suite is
    locked; the locked contract after.
    """
    from app.acceptance import interface_contract

    checks = interface_contract.parse(list(contract_lines))[0] if contract_lines else interface_contract.the_locked_contract(repo_root)
    empty = [c for c in checks if c.kind == "http" and c.method == "DELETE"
             and 204 in (c.statuses or (c.status,)) and not any(200 <= x < 300 and x != 204 for x in (c.statuses or (c.status,)))]
    if not empty:
        return []
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        starts = [m.start() for m in _A_TEST_CALL.finditer(text)]
        # What a request sends is blanked to the same length, so only what a test reads of an answer is an assertion.
        read_only = _A_HEADER_SENT.sub(lambda m: " " * len(m.group(0)), text)
        lines: list[int] = []
        for at, start in enumerate(starts):
            end = starts[at + 1] if at + 1 < len(starts) else len(text)
            block = text[start:end]
            if not _ASSERTS_JSON_CONTENT.search(read_only[start:end]):
                continue
            looped = _inside_a_loop_over_a_delete(text, start)
            if looped or _A_DELETE_ENTRY.search(block):
                lines.append(text.count("\n", 0, start) + 1)
            elif _A_DELETE_CALL.search(block):
                # Measured on one run: a lifecycle test read the list's content type and later sent a DELETE. When
                # the test names the answers it reads, only a DELETE's own answer counts.
                read = set(_HEADERS_READ_OF.findall(block))
                # And a delete asserted to answer with an error is not the 204: measured on one run, a delete of a
                # missing note answering 404 as JSON was called a JSON check on a 204.
                the_204 = {name for name in read & set(_A_DELETE_S_ANSWER.findall(block))
                           if not _asserted_to_answer_with_an_error(block, name)}
                if not read or the_204:
                    lines.append(text.count("\n", 0, start) + 1)
        if lines:
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line(s) {', '.join(map(str, lines[:8]))}: a test asserts a JSON "
                f"content type on a DELETE the interface contract answers with 204 (`{empty[0].line}`). A 204 has no "
                "body and so no content type: the test fails on every product that keeps the contract. Leave the "
                "DELETE out of the content-type check, or check it only on the 404 answer."
            )
    return problems[:6]


#: `const res = await request.post('/notes'`: the name, the verb and the literal path (to its first `?`, quote or `${`).
_A_NAMED_CALL = re.compile(
    r"""\b(?:const|let|var)?\s*([A-Za-z_$][\w$]*)\s*=\s*await\s+request\s*\.\s*(get|post|put|patch|delete)\s*\(\s*['"`]([^'"`?]*)"""
)
#: `expect(res.status()).toBe(200)` or `.toEqual(200)`: the name and the status.
_A_STATUS_ASSERTED = re.compile(r"expect\s*\(\s*([A-Za-z_$][\w$]*)\s*\.\s*status\s*\(\s*\)\s*\)\s*\.\s*(?:toBe|toEqual)\s*\(\s*(\d{3})\s*\)")
#: A loop entry naming a call: `{ method: 'post', path: '/notes' ... }` (`url:` too), either key first.
_AN_ENTRY = re.compile(
    r"""\{(?:[^{}]|\{[^{}]*\})*?\bmethod\s*:\s*['"`](get|post|put|patch|delete)['"`](?:[^{}]|\{[^{}]*\})*?"""
    r"""\b(?:path|url)\s*:\s*['"`]([^'"`?]*)(?:[^{}]|\{[^{}]*\})*\}"""
    r"""|\{(?:[^{}]|\{[^{}]*\})*?\b(?:path|url)\s*:\s*['"`]([^'"`?]*)['"`](?:[^{}]|\{[^{}]*\})*?"""
    r"""\bmethod\s*:\s*['"`](get|post|put|patch|delete)(?:[^{}]|\{[^{}]*\})*\}""",
    re.I,
)
#: An entry that says its own status (`status: 201`), which a loop then asserts instead of one number for all.
_AN_ENTRY_S_OWN_STATUS = re.compile(r"\b(?:status|expected\w*)\s*:\s*\d{3}")


def _the_successes_by_route(checks: Sequence[Any]) -> list[tuple[str, re.Pattern[str], set[int], str]]:
    """Each route of the contract: its method, its path as a pattern, the 2xx statuses it may answer, and a line."""
    routes: dict[tuple[str, str], list[Any]] = {}
    for check in checks:
        if getattr(check, "kind", "") == "http" and check.method and check.path:
            routes.setdefault((check.method.upper(), check.path.rstrip("/") or "/"), []).append(check)
    found = []
    for (method, path), lines in routes.items():
        ok = {x for c in lines for x in (c.statuses or (c.status,)) if 200 <= x < 300}
        if not ok:
            continue
        pattern = re.compile(
            "^" + re.sub(r"\\\{[^}]*\\\}|/:[A-Za-z_]\w*", lambda m: "/[^/]+" if m.group(0).startswith("/") else "[^/]+",
                         re.escape(path)) + "/?$"
        )
        found.append((method, pattern, ok, next(c.line for c in lines if set(c.statuses or (c.status,)) & ok)))
    return found


def _the_route(routes: list[tuple[str, re.Pattern[str], set[int], str]], method: str, path: str):
    path = re.sub(r"\$\{[^}]*\}", "x", path).rstrip("/") or "/"
    return next(((ok, line) for m, pattern, ok, line in routes if m == method.upper() and pattern.match(path)), None)


def tests_whose_success_status_the_contract_does_not_give(
    repo_root: str | Path, contract_lines: Sequence[str] = ()
) -> list[str]:
    """Tests asserting a success status the interface contract never gives for that call.

    Measured on one run: a test looped over `GET /health` and `POST /notes` asserting `status()` is 200 for both; the
    contract says `POST /notes -> 201`, so the test fails on every product that keeps it. It named no criterion, so the
    rounds counted every criterion green beside a red suite. Only a 2xx asserted where the contract gives another 2xx
    for the same method and path is named: a refusal a test sends on purpose (a 400 for a missing field) may be on a
    line of its own or none. `contract_lines`: the specification's, before the suite is locked; the locked contract
    after.
    """
    from app.acceptance import interface_contract

    checks = interface_contract.parse(list(contract_lines))[0] if contract_lines else interface_contract.the_locked_contract(repo_root)
    routes = _the_successes_by_route(checks)
    if not routes:
        return []
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        starts = [m.start() for m in _A_TEST_CALL.finditer(text)]
        wrong: list[str] = []
        for at, start in enumerate(starts):
            block = text[start:starts[at + 1] if at + 1 < len(starts) else len(text)]
            line_of = lambda offset: text.count("\n", 0, start + offset) + 1  # noqa: E731
            calls = [(call.start(), call.group(1), call.group(2), call.group(3)) for call in _A_NAMED_CALL.finditer(block)]
            entries = [
                ((m.group(1) or m.group(4)), (m.group(2) if m.group(1) else m.group(3)), m.group(0))
                for m in _AN_ENTRY.finditer(block)
            ]
            for asserted in _A_STATUS_ASSERTED.finditer(block):
                name, status = asserted.group(1), int(asserted.group(2))
                if not 200 <= status < 300:
                    continue
                # The call the name was last given before the assertion: one name may hold several answers in turn.
                named = next(((verb, where) for at_, held, verb, where in reversed(calls)
                              if held == name and at_ < asserted.start()), None)
                if named and not named[1].startswith(("http", "$")):
                    route = _the_route(routes, *named)
                    if route and status not in route[0]:
                        wrong.append(f"line {line_of(asserted.start())}: `{named[0].upper()} {named[1]}` asserted {status}, "
                                     f"the contract gives {'/'.join(map(str, sorted(route[0])))} (`{route[1]}`)")
                    continue
                for method, where, entry in entries:
                    if _AN_ENTRY_S_OWN_STATUS.search(entry):
                        continue
                    route = _the_route(routes, method, where)
                    if route and status not in route[0]:
                        wrong.append(f"line {line_of(asserted.start())}: every entry of its loop asserted {status}, but "
                                     f"`{method.upper()} {where}` is given {'/'.join(map(str, sorted(route[0])))} (`{route[1]}`)")
        if wrong:
            problems.append(
                f"`{path.relative_to(root).as_posix()}`: a test asserts a success status the interface contract does "
                f"not give for that call - {'; '.join(sorted(set(wrong))[:6])}. It fails on every product that keeps "
                "the contract. Assert the status the contract gives for each call; in a loop over several, give each "
                "entry its own expected status."
            )
    return problems[:6]


#: A string or template literal: its body.
_A_LITERAL = r"(?:`((?:[^`\\]|\\.)*)`|'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\")"
#: `field: <literal>` inside a request's `data: { ... }`.
_A_FIELD_SENT = re.compile(r"\b(\w+)\s*:\s*" + _A_LITERAL)
#: `data: {` - where a request's fields begin.
_DATA_OPENS = re.compile(r"\bdata\s*:\s*\{")
#: `.title.startsWith(<literal>)`, `.title.includes(...)`, `.title.endsWith(...)`, or `.title === <literal>`.
_A_FIELD_FILTERED = re.compile(
    r"\.(\w+)\s*(?:\.\s*(startsWith|includes|endsWith)\s*\(\s*" + _A_LITERAL + r"\s*\)|===\s*" + _A_LITERAL + r")")
_INTERPOLATED = re.compile(r"\$\{([^}]*)\}")
#: `typeof` ending right before a matched field: what is compared is the value's type (`typeof n.title === 'string'`).
_A_TYPE_TEST_BEFORE = re.compile(r"\btypeof\s+[\w$\]\[.]*$")
#: A helper called with the fixture first, and the rest of its arguments: `createNote(request, 'a', 'b')`.
_A_CALL_GIVEN_THE_FIXTURE = re.compile(r"\b[A-Za-z_$][\w$]*\s*\(\s*request\s*,([^;]*?)\)\s*;")


def _the_brace_that_closes(text: str, after: int) -> int:
    """Where the `{` just before `after` closes, past quoted and template text; the end of `text` if it never does."""
    depth, at, quote = 1, after, ""
    while at < len(text):
        char = text[at]
        if quote:
            if char == "\\":
                at += 1
            elif char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if not depth:
                return at
        at += 1
    return len(text)


def _literal_of(match: re.Match[str], first: int) -> str:
    return next((g for g in match.groups()[first:first + 3] if g is not None), "")


def _as_made(template: str) -> str:
    """A sent value with each `${expr}` as a token of its own, the same for the same expression."""
    return _INTERPOLATED.sub(lambda m: "\x00" + " ".join(m.group(1).split()) + "\x00", template)


def _as_sought(template: str, made: set[str]) -> str:
    """A filter as a pattern: `${expr}` the test also sent is that token; any other may be anything."""
    parts, last = [], 0
    for m in _INTERPOLATED.finditer(template):
        parts.append(re.escape(template[last:m.start()]))
        expr = " ".join(m.group(1).split())
        parts.append(re.escape("\x00" + expr + "\x00") if expr in made else ".*")
        last = m.end()
    parts.append(re.escape(template[last:]))
    return "".join(parts)


def tests_that_filter_for_what_they_never_made(repo_root: str | Path) -> list[str]:
    """Tests that look in a list for values by a pattern none of the values they sent could match.

    Measured on one run: a test created `list-a-${slug}` and `list-b-${slug}`, kept the notes whose title
    `startsWith(`list-${slug}-`)` and expected two - none of its titles starts so, and no product can pass it. The QA
    lead read the test twice and called it sound. Found by its shape: the fields a test sends in `data: { ... }`,
    the same field filtered by a literal, each `${expr}` the test also sent held fixed and any other free.
    """
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        starts = [m.start() for m in _A_TEST_CALL.finditer(text)]
        found: list[str] = []
        for at, start in enumerate(starts):
            block = text[start:starts[at + 1] if at + 1 < len(starts) else len(text)]
            sent: dict[str, list[str]] = {}
            for opened in _DATA_OPENS.finditer(block):
                end = _the_brace_that_closes(block, opened.end())
                for field in _A_FIELD_SENT.finditer(block[opened.end():end]):
                    sent.setdefault(field.group(1), []).append(_literal_of(field, 1))
            # And what it sends through a helper given the fixture, by position, not field: measured on one run,
            # `createNote(request, 'QA-crud-title', ...)` then `n.title === 'QA-crud-title'` was flagged as never sent.
            through_a_helper = [
                _literal_of(value, 0)
                for call in _A_CALL_GIVEN_THE_FIXTURE.finditer(block)
                for value in re.finditer(_A_LITERAL, call.group(1))
            ]
            if not sent:
                continue
            for wanted in _A_FIELD_FILTERED.finditer(block):
                if _A_TYPE_TEST_BEFORE.search(block[max(0, wanted.start() - 80):wanted.start() + 1]):
                    # `typeof n.title === 'string'` compares the value's type, not the value: measured on one run, it was
                    # read as keeping titles equal to "string", and a right test was sent back for repair.
                    continue
                field, how = wanted.group(1), wanted.group(2) or "==="
                literal = _literal_of(wanted, 2) if wanted.group(2) else _literal_of(wanted, 5)
                values = (sent.get(field) or []) + (through_a_helper if sent.get(field) or through_a_helper else [])
                if not values or not literal:
                    continue
                made = {" ".join(e.split()) for v in values for e in _INTERPOLATED.findall(v)}
                pattern = _as_sought(literal, made)
                rule = {"startsWith": f"{pattern}", "endsWith": f".*{pattern}$", "includes": f".*{pattern}",
                        "===": f"{pattern}$"}[how]
                if any(re.match(rule, _as_made(v), re.S) for v in values):
                    continue
                line = text.count("\n", 0, start + wanted.start()) + 1
                shown = ", ".join(f"`{v}`" for v in values[:4])
                found.append(f"line {line}: it keeps the `{field}` values that {how if how != '===' else 'equal'} "
                             f"`{literal}`, and none it sent ({shown}) could")
        if found:
            problems.append(
                f"`{path.relative_to(root).as_posix()}`: a test looks for values none of the values it sent could be - "
                + "; ".join(found[:6])
                + ". It fails on every product. Look for what the test itself sent."
            )
    return problems[:6]


#: A service a test starts with the harness's helper: its name, and what it was started with.
_A_SERVICE_STARTED = re.compile(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*await\s+startService\s*\(([^)]*)\)")


#: A write the test sends to the suite's own server: the `request` fixture with a path, not another service's address.
_A_WRITE_TO_THE_SUITE_S_SERVER = re.compile(r"""\brequest\s*\.\s*(?:post|put|patch)\s*\(\s*['"`]/""")


def tests_that_restart_on_data_they_never_wrote(repo_root: str | Path) -> list[str]:
    """Restart tests that start a service on a fresh data folder, send it nothing, and restart on that folder.

    Measured on one run: the restart test wrote its record through the `request` fixture - the suite's own server,
    with its own data folder - then started a service on a fresh folder, stopped it, started a second on that folder
    and read the record from it: 404 on every product, and the only acceptance test left failing. A service whose
    `baseURL` the test never uses received nothing, so the one restarted on its `dataDir` starts empty.
    """
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        starts = [m.start() for m in _A_TEST_CALL.finditer(text)]
        for at, start in enumerate(starts):
            block = text[start:starts[at + 1] if at + 1 < len(starts) else len(text)]
            for started in _A_SERVICE_STARTED.finditer(block):
                name, given = started.group(1), started.group(2)
                if "dataDir" in given:
                    continue
                # One service, no restart: the test writes through the suite's own server and reads the record back
                # from a service it started on a fresh folder, which never saw the write. Measured on one run: the
                # QA lead named this at the lock, and the test failed on every product until the attempt ran out.
                elsewhere = _A_WRITE_TO_THE_SUITE_S_SERVER.search(block[:started.start()])
                to_it = re.search(rf"\b(?:post|put|patch)\s*\(\s*`?\$?\{{?\s*{re.escape(name)}\s*\.\s*baseURL", block)
                read_back = re.search(rf"\b{re.escape(name)}\s*\.\s*baseURL\b", block[started.end():])
                if elsewhere and read_back and not to_it:
                    line = text.count("\n", 0, start + started.start()) + 1
                    problems.append(
                        f"`{path.relative_to(root).as_posix()}` line {line}: the test writes through `request` to "
                        f"the suite's own server, then reads the record back from `{name}`, a service it started on a "
                        f"fresh data folder. `{name}` never saw that write, so it answers without the record on every "
                        f"product. Write through `{name}.baseURL`, stop it, start a second service on `{name}.dataDir`, "
                        "and read the record from that one."
                    )
                    break
                if re.search(rf"\b{re.escape(name)}\s*\.\s*baseURL\b", block):
                    continue
                if not re.search(rf"dataDir\s*:\s*{re.escape(name)}\s*\.\s*dataDir\b", block[started.end():]):
                    continue
                line = text.count("\n", 0, start + started.start()) + 1
                problems.append(
                    f"`{path.relative_to(root).as_posix()}` line {line}: the test starts `{name}` on a fresh data "
                    f"folder and never sends it anything (`{name}.baseURL` is not used), then starts a service on "
                    f"`{name}.dataDir` and reads from it. What it wrote through `request` went to the suite's own "
                    f"server, whose data folder is another one, so the restarted service starts empty on every "
                    f"product. Write through `{name}.baseURL` before `{name}.stop()` - `await request.post({name}"
                    f".baseURL + '/...', {{ data: {{ ... }} }})` - and read the same record back from the second "
                    "service."
                )
                break
    return problems[:6]


#: A path on the suite's own server, in quotes: `'/notes'`, `` `${baseURL}/notes` ``. A query, an interpolated piece or
#: another service's address is not one, so `/notes?tag=mine` and `${svc.baseURL}/notes` are left alone.
_THE_SUITE_S_PATH = r"""['"`](?:\$\{\s*(?:baseURL|baseUrl|BASE_URL|BASE|base)\s*\})?(/[\w./-]*)['"`]"""
_A_WRITE_TO_A_PATH = re.compile(
    r"\.(?:post|put|patch)\s*\(\s*" + _THE_SUITE_S_PATH
    + r"|\bfetch\s*\(\s*" + _THE_SUITE_S_PATH + r"""\s*,[^;]{0,200}?method\s*:\s*['"`](?:post|put|patch)['"`]""",
    re.I,
)
#: A read of a path. What follows the path is kept: options may narrow the list.
_A_READ_OF_A_PATH = r"(?:\.get|\bfetch)\s*\(\s*" + _THE_SUITE_S_PATH + r"\s*(\)|,[^;]{0,200}?\))"
_A_RESPONSE_READ = re.compile(r"\b([A-Za-z_$][\w$]*)\s*=\s*await\s+[\w$.]*?" + _A_READ_OF_A_PATH)
_READ_DIRECTLY = re.compile(r"await\s*\(\s*await\s+[\w$.]*?" + _A_READ_OF_A_PATH + r"\s*\)\s*\.\s*json\s*\(\s*\)")
#: A count or an empty list asserted exactly. `.not`, a computed number and `toBeGreaterThanOrEqual` do not match.
_AN_EXACT_COUNT = re.compile(
    r"expect\s*\(\s*(?P<read>\(?\s*await[^;\n]*?|[A-Za-z_$][\w$]*(?:\s*\.\s*length)?)\s*\)\s*\.\s*"
    r"(?P<how>(?:toBe|toEqual|toStrictEqual|toHaveLength)\s*\(\s*(?P<count>\d+)\s*\)|(?:toEqual|toStrictEqual)\s*\(\s*\[\s*\]\s*\))"
)
#: A position in a list asserted exactly: `expect(list[0].id).toBe(note1.id)`, `expect(list.at(0)).toEqual(...)`.
_A_POSITION_ASSERTED = re.compile(
    r"expect\s*\(\s*(?P<read>[A-Za-z_$][\w$]*)\s*(?:\[\s*(?P<at>\d+)\s*\]|\.\s*at\s*\(\s*(?P<at2>\d+)\s*\))"
    r"(?:\s*\.\s*[A-Za-z_$][\w$]*)*\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual|toMatchObject)\s*\("
)
#: A list scoped to someone: the count is that someone's, and no other test's writes reach it.
_SCOPED_TO_SOMEONE = re.compile(
    r"authorization|bearer|cookie|\btoken\b|storageState|extraHTTPHeaders|newContext|sign_?-?in|log_?-?in|sign_?-?up|register",
    re.I,
)
_NARROWING_OPTIONS = re.compile(r"\b(?:params|headers)\s*:")
_A_CLEARING_CALL = r"\b\w*(?:clear|clean|reset|wipe|empty|purge|truncate|removeall|deleteall)\w*\s*\("
_DELETES_IN_A_LOOP = (r"(?:\bfor\s*\(|\.forEach\s*\(|\.map\s*\()[\s\S]{0,300}?"
                      r"""(?:\.delete\s*\(|method\s*:\s*['"`]delete['"`])""")
_A_HOOK = re.compile(r"\b(?:beforeEach|beforeAll|afterEach|afterAll)\s*\(")
_A_NAMED_HELPER = re.compile(
    r"(?:\bfunction\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{|"
    r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>\s*(\{)?)"
)
#: How far a hook's own text is read for what it does.
_MOST_OF_A_HOOK = 800
#: The failure a shared list gives: more came back than the test expected, or an empty list that was not.
_EXPECTED_A_COUNT = re.compile(r"Expected(?: length)?:\s*(\d+)\s*\n\s*Received(?: length)?:\s*(\d+)")
_AN_ANSI_COLOUR = re.compile(r"\x1b\[[0-9;]*m")


def _the_helpers_in(text: str) -> dict[str, str]:
    """{name: its body} of each function a file defines by name, a body with no braces ending with its line."""
    helpers: dict[str, str] = {}
    for found in _A_NAMED_HELPER.finditer(text):
        name = found.group(1) or found.group(2)
        braced = found.group(1) is not None or found.group(3) is not None
        end = _the_brace_that_closes(text, found.end()) if braced else text.find("\n", found.end())
        helpers[name] = helpers.get(name, "") + text[found.end():end if end > found.end() else len(text)]
    return helpers


def _without_helper_bodies(text: str) -> str:
    """The text with each helper's body blanked, keeping every position: a helper writes only when it is called."""
    kept = list(text)
    for found in _A_NAMED_HELPER.finditer(text):
        if found.group(1) is None and found.group(3) is None:
            continue
        end = _the_brace_that_closes(text, found.end())
        if end > found.end():
            kept[found.end():end] = " " * (end - found.end())
    return "".join(kept)


def _paths_written_in(text: str) -> set[str]:
    return {(m.group(1) or m.group(2)).rstrip("/") or "/" for m in _A_WRITE_TO_A_PATH.finditer(text)}


def _the_list_read_by(block: str, read: str, at: int) -> str | None:
    """The route whose whole list `read` is at `at`, or None when it is anything else: filtered, narrowed, reassigned."""
    direct = _READ_DIRECTLY.search(read)
    if direct:
        return None if _NARROWING_OPTIONS.search(direct.group(2)) else direct.group(1).rstrip("/") or "/"
    held = re.fullmatch(r"\(?\s*await\s+([A-Za-z_$][\w$]*)\s*\.\s*json\s*\(\s*\)\s*\)?", read.strip())
    if held:
        response = held.group(1)
    else:
        assignments = list(re.finditer(rf"(?<![.\w$]){re.escape(read)}\s*=(?![=>])", block[:at]))
        if not assignments:
            return None
        rest = block[assignments[-1].end():at]
        statement = rest.split(";", 1)[0].split("\n", 1)[0].strip()
        bound = re.fullmatch(r"\(?\s*await\s+([A-Za-z_$][\w$]*)\s*\.\s*json\s*\(\s*\)\s*\)?", statement)
        if bound:
            response = bound.group(1)
        else:
            whole = _READ_DIRECTLY.fullmatch(statement)
            if not whole or _NARROWING_OPTIONS.search(whole.group(2)):
                return None
            return whole.group(1).rstrip("/") or "/"
    reads = list(re.finditer(rf"(?<![.\w$]){re.escape(response)}\s*=(?![=>])", block[:at]))
    if not reads:
        return None
    made = _A_RESPONSE_READ.match(block, reads[-1].start())
    if made is None or _NARROWING_OPTIONS.search(made.group(3)):
        return None
    return made.group(2).rstrip("/") or "/"


def _more_came_back(message: str, count: str | None) -> bool:
    """Whether a failure's message shows the shared list's fault: more records than expected, not fewer."""
    plain = _AN_ANSI_COLOUR.sub("", message)
    if count is None:
        return bool(re.search(r"^\s*-\s*Array \[\]\s*$", plain, re.M) and re.search(r"^\s*\+\s*Array \[", plain, re.M))
    return any(int(wanted) == int(count) and int(got) > int(wanted) for wanted, got in _EXPECTED_A_COUNT.findall(plain))


#: A page's list counted exactly: `expect(page.getByRole('listitem')...).toHaveCount(2)`, or through a name bound to it.
_A_LIST_ITEMS = re.compile(r"""getByRole\(\s*['"]listitem['"]\s*\)(?P<narrowed>(?:\s*\.\s*filter\(\s*\{[^}]*\}\s*\))*)""")
_A_PAGE_COUNT = re.compile(r"""expect\(\s*(?P<read>[^;]*?)\s*\)\s*\.\s*toHaveCount\(\s*(?P<count>\d+)\s*\)""", re.S)
_HAS_TEXT = re.compile(r"""hasText:\s*(['"])((?:(?!\1).)+)\1""")
_A_FILTER_TYPED = re.compile(
    r"""getBy(?:Label|Role|Placeholder)\([^)]*(?:filter|search)[^)]*\)\s*\.\s*fill\(\s*(['"`])((?:(?!\1).)*)\1""", re.I)


def page_tests_that_count_a_shared_list(repo_root: str | Path, result: AcceptanceResult | None = None) -> list[str]:
    """Page tests that count every item of a list, or the items a value other tests also give, on a shared service.

    Measured on three full-stack runs: a test expected `getByRole('listitem')` to hold exactly 2 while every test adds
    records to the one service the suite starts; another narrowed the list by the tag "A" that five tests gave their
    records and expected exactly 2. `tests_that_count_a_list_other_tests_write_to` reads API routes only, so both were
    locked and charged to the product. Until the lock, the shape; once locked, a failing test only when its own message
    shows more came back than it expected; a passing test never.
    """
    from app.acceptance.requests import _A_SHARED_SERVICE  # noqa: PLC0415 - requests imports this module

    found = contract.the_pack(repo_root)
    if found is None or getattr(found[0], "kind", "") != "fullstack" or "fullstack" not in _A_SHARED_SERVICE:
        return []
    known = result is not None and result.ran and bool(result.report.tests)
    failing = {t.name: t.message for t in result.report.tests if t.outcome == "failed"} if known else {}
    # Unlike the API check, the shape is enough until the lock: at the lock the starting page passes some tests while
    # every count meets an empty list, so proof that more came back cannot exist yet (measured: locked again).
    needs_proof = known and is_locked(repo_root)
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = _A_COMMENT_LINE.sub("", path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        hooks = "\n".join(text[m.start():m.start() + _MOST_OF_A_HOOK] for m in _A_HOOK.finditer(text))
        if re.search(_A_CLEARING_CALL, hooks, re.I) or re.search(_DELETES_IN_A_LOOP, hooks, re.I):
            continue
        starts = [m.start() for m in _A_TEST_DECLARED.finditer(text)]
        blocks = [(start, text[start:starts[at + 1] if at + 1 < len(starts) else len(text)])
                  for at, start in enumerate(starts)]
        for at, (start, block) in enumerate(blocks):
            others = "\n".join(b for n, (_, b) in enumerate(blocks) if n != at)
            bound = {m.group(1): m.group(2) for m in re.finditer(
                r"""(?:const|let|var)\s+(\w+)\s*=\s*(page\s*\.\s*getByRole\(\s*['"]listitem['"]\s*\)[^;\n]*)""", block)}
            titled = _A_DECLARED_TITLE.match(block)
            title = titled.group(1).strip() if titled else ""
            for count in _A_PAGE_COUNT.finditer(block):
                read = count.group("read").strip()
                # A bound locator, narrowed further where it is read: `filteredItems.filter({ hasText: tag })`.
                named = re.match(r"(\w+)([\s\S]*)", read)
                expression = bound[named.group(1)] + named.group(2) if named and named.group(1) in bound else read
                items = _A_LIST_ITEMS.search(expression)
                if items is None:
                    continue
                narrowing = expression[items.start():]
                # None of the test's own records left is a fair count of 0; no record at all on the whole list is not,
                # on a service other tests write to. Measured on one run: "an invalid bookmark is refused" counted the
                # whole list as 0 after other tests had saved theirs, and a dispute reopened the suite after the build.
                if int(count.group("count")) < 1 and (".filter(" in narrowing or _HAS_TEXT.search(narrowing)):
                    continue
                # Narrowed by a value held in a name or made at run time, not a quoted one: the test's own, as far as
                # its text shows. Measured on one run: six counts narrowed by a unique tag in a name were sent back.
                if ".filter(" in narrowing and not _HAS_TEXT.search(narrowing):
                    continue
                before = block[:count.start()]
                # A test that empties the list first knows what it holds, as the API check allows.
                if re.search(_A_CLEARING_CALL, before, re.I) or re.search(_DELETES_IN_A_LOOP, before, re.I):
                    continue
                values = [m.group(2) for m in _HAS_TEXT.finditer(narrowing)]
                # A list narrowed by typing into the page's filter: the value last typed there, if any is left.
                typed = [m.group(2) for m in _A_FILTER_TYPED.finditer(before)]
                if typed and typed[-1].strip():
                    values.append(typed[-1])
                shared = [v for v in values if re.search(rf"""(['"`]){re.escape(v)}\1""", others)]
                if values and not shared:
                    continue
                if known:
                    messages = [m for name, m in failing.items() if title and title in name]
                    if not messages or (needs_proof and not any(_more_came_back(m, count.group("count")) for m in messages)):
                        continue
                line = text.count("\n", 0, start + count.start()) + 1
                what = (f"the list's items narrowed by '{shared[0]}', a value other tests give their records too"
                        if shared else "every item of the page's list")
                problems.append(
                    f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` counts {what} "
                    f"(`toHaveCount({count.group('count')})`), but the suite starts one service for all its tests, so "
                    "other tests' records are in that list as well and the count holds on no product once they run. "
                    "Count only this test's own records: give them a title or value no other test uses, and narrow "
                    "the list by it."
                )
    return problems[:6]


#: A number a file keeps for itself at its top: `let nextId = 0;`.
_A_FILE_S_COUNTER = re.compile(r"(?m)^[ \t]*(?:let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*;?[ \t]*$")
#: A write anywhere in a file: another file that makes records.
_ANY_WRITE = re.compile(r"""\.(?:post|put)\s*\(|method\s*:\s*['"`](?:post|put)['"`]""", re.I)
#: A field that holds a record's id, as a test reads it.
_AN_ID_FIELD = r"(?:id|_id|[A-Za-z_$][\w$]*Id|[A-Za-z_$][\w$]*_id)"
_A_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)


def _the_counted(value: str, counter: str, makers: set[str]) -> bool:
    """Whether a declaration's value takes the next number of `counter`: `++n`, `n++`, `n += 1` or a maker of it."""
    value = value.strip().removeprefix("await ").strip()
    c = re.escape(counter)
    return bool(re.fullmatch(rf"\+\+\s*{c}|{c}\s*\+\+|\(?\s*{c}\s*\+=\s*1\s*\)?", value)
                or any(re.fullmatch(rf"{re.escape(maker)}\s*\(\s*\)", value) for maker in makers))


def _where_it_is_taken_as_an_id(block: str, name: str) -> re.Match | None:
    """Where a test uses `name` as the id the service gave a record: compared with a record's id, or put in a path."""
    v = re.escape(name)
    return re.search(
        rf"\.{_AN_ID_FIELD}\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*{v}\s*\)"
        rf"|toHaveProperty\s*\(\s*['\"`]{_AN_ID_FIELD}['\"`]\s*,\s*{v}\s*\)"
        rf"|\.{_AN_ID_FIELD}\s*===?\s*{v}(?![\w$])|(?<![\w$.]){v}\s*===?\s*[A-Za-z_$][\w$]*\s*\.\s*{_AN_ID_FIELD}(?![\w$])"
        rf"|['\"][^'\"\n]*/['\"]\s*\+\s*{v}(?![\w$])|`[^`\n]*/\$\{{\s*{v}\s*\}}",
        block,
    )


def tests_that_expect_the_ids_they_counted(repo_root: str | Path, result: AcceptanceResult | None = None) -> list[str]:
    """Tests that take a number their own file counts as the id the service gives a record, on a suite whose files
    share one service and one store and other files make records in it (LF.1710).

    Measured on one run (a Go service, three spec files): each file kept `let nextId = 0` and asserted that the service
    gave its notes ids 1, 2, 3...; the notes of the file before it were already in the one store, six tests saw 6 or 14,
    each passed when its file ran alone, and the sprint was fixed and planned again for an hour against a right product.
    A test on a service of its own (`startService`) is left alone, and so is a name the test sets again (from the
    service's answer). Once results are known, only a failing test is named.
    """
    from app.acceptance.requests import shares_one_service  # noqa: PLC0415 - requests imports this module

    if not shares_one_service(repo_root):
        return []
    root = Path(repo_root)
    texts: dict[Path, str] = {}
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            read = _A_COMMENT_LINE.sub("", path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        # A block comment says nothing a test does (a note above the next test naming `startService`), lines kept.
        texts[path] = _A_BLOCK_COMMENT.sub(lambda found: re.sub(r"[^\n]", " ", found.group(0)), read)
    known = result is not None and result.ran and bool(result.report.tests)
    failing = [t.name for t in result.report.tests if t.outcome == "failed"] if known else []
    problems: list[str] = []
    for path, text in texts.items():
        counters = dict(_A_FILE_S_COUNTER.findall(text))
        if not counters or not any(_ANY_WRITE.search(other) for elsewhere, other in texts.items() if elsewhere != path):
            continue
        starts = [m.start() for m in _A_TEST_DECLARED.finditer(text)]
        if not starts:
            continue
        helpers = _the_helpers_in(text[:starts[0]])
        taken: list[tuple[int, str, str, str, str, str]] = []
        for counter, first in counters.items():
            c = re.escape(counter)
            makers = {name for name, body in helpers.items()
                      if re.search(rf"\+\+\s*{c}(?![\w$])|(?<![\w$.]){c}\s*\+\+|(?<![\w$.]){c}\s*\+=\s*1\b", body)}
            for at, start in enumerate(starts):
                block = text[start:starts[at + 1] if at + 1 < len(starts) else len(text)]
                if re.search(r"\bstartService\s*\(", block):
                    continue
                titled = _A_DECLARED_TITLE.match(block)
                title = titled.group(1).strip() if titled else ""
                if known and not (title and any(title in name for name in failing)):
                    continue
                for declared in re.finditer(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*([^;\n]+)", block):
                    name, value = declared.groups()
                    if not _the_counted(value, counter, makers):
                        continue
                    rest = block[declared.end():]
                    if re.search(rf"(?<![\w$.]){re.escape(name)}\s*=(?![=>])", rest):
                        continue
                    used = _where_it_is_taken_as_an_id(rest, name)
                    if used is None:
                        continue
                    line = text.count("\n", 0, start + declared.end() + used.start()) + 1
                    taken.append((line, title, name, counter, first, " ".join(used.group(0).split())))
                    break
        if not taken:
            continue
        taken.sort()
        _, _, name, counter, first, how = taken[0]
        lines = ", ".join(str(line) for line, *_ in taken)
        titles = ", ".join(f"`{title}`" for _, title, *_ in taken[:8])
        problems.append(
            f"`{path.relative_to(root).as_posix()}` line(s) {lines}: {titles} take a number this file counts for "
            f"itself from `{counter}` (starting again at {first} in every file) as the id the service gives their "
            f"record (`{how}`, with `{name}`). The suite runs every file against one service and one store, started "
            "once, and other files make records in it too, so the ids the service gives depend on what ran before "
            "this file and no product can match the count. Read the id from the service's own answer - the response "
            "to the create - and use that throughout each test; keep every assertion its criterion makes. This is "
            "about the tests, not the product."
        )
    return problems[:6]


def tests_that_count_a_list_other_tests_write_to(repo_root: str | Path, result: AcceptanceResult | None = None) -> list[str]:
    """Tests that assert an exact length or an empty list on a route other tests of the suite also write to.

    Measured on one run: a test expected `/notes` to hold exactly 2 and received 8, because the suite shares one
    service and its data among all its tests. No fixer could satisfy it, and the run spent six fix stages before any
    dispute. Left alone: a list filtered first, a count compared with an earlier count, a test or a file on a service
    of its own, a test that empties the list first, a list scoped to a signed-in user, a route nothing else writes to.

    The kept packs give every service and full-stack suite one server for the whole run, one worker in file order, and
    no fresh store per test, so this holds for those kinds only; a suite with no pack is not assumed to share anything.

    Once results are known, a passing test is never named: an earlier test may have cleaned up after itself, so the
    count is fragile but works, and reopening a working suite costs more than the risk. Once the product answers (the
    suite is locked, or anything passed), a failing test is named only if its own message shows more came back than
    expected: fewer, or a failure before the count, is the product's to answer for. Before that, nothing is known and
    the shape alone is named, while it costs the writer one round.
    """
    from app.acceptance.requests import _A_SHARED_SERVICE  # noqa: PLC0415 - requests imports this module

    found = contract.the_pack(repo_root)
    if found is None or getattr(found[0], "kind", "") not in _A_SHARED_SERVICE:
        return []
    root = Path(repo_root)
    texts: dict[Path, str] = {}
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            texts[path] = _A_COMMENT_LINE.sub("", path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    helpers: dict[str, str] = {}
    for text in texts.values():
        for name, body in _the_helpers_in(text).items():
            helpers[name] = helpers.get(name, "") + "\n" + body

    def calls(block: str) -> set[str]:
        return {name for name in helpers if re.search(rf"(?<![.\w$]){re.escape(name)}\s*\(", block)}

    written_by_helper = {name: _paths_written_in(_without_helper_bodies(body)) for name, body in helpers.items()}
    for _ in range(3):  # A helper that calls a helper.
        for name, body in helpers.items():
            for called in calls(body) - {name}:
                written_by_helper[name] |= written_by_helper[called]
    clearing = [name for name, body in helpers.items() if re.search(_DELETES_IN_A_LOOP, body, re.I)]

    def clears(block: str) -> bool:
        return bool(re.search(_A_CLEARING_CALL, block, re.I) or re.search(_DELETES_IN_A_LOOP, block, re.I)
                    or any(re.search(rf"(?<![.\w$]){re.escape(name)}\s*\(", block) for name in clearing))

    # A test's blocks by file, and which of them write to which route, leaving out files on a server of their own.
    blocks: dict[Path, list[tuple[int, str]]] = {}
    writers: dict[str, set[tuple[Path, int]]] = {}
    for path, text in texts.items():
        starts = [m.start() for m in _A_TEST_DECLARED.finditer(text)]
        if not starts:
            continue
        hooks = "\n".join(text[m.start():m.start() + _MOST_OF_A_HOOK] for m in _A_HOOK.finditer(text))
        if "startService(" in text[:starts[0]].replace(" ", "") or re.search(r"\bstartService\s*\(", hooks):
            continue
        blocks[path] = [(start, text[start:starts[at + 1] if at + 1 < len(starts) else len(text)])
                        for at, start in enumerate(starts)]
        for start, block in blocks[path]:
            paths = _paths_written_in(_without_helper_bodies(block))
            for name in calls(block):
                paths |= written_by_helper[name]
            for route in paths:
                writers.setdefault(route, set()).add((path, start))

    known = result is not None and result.ran and bool(result.report.tests)
    failing = {t.name: t.message for t in result.report.tests if t.outcome == "failed"} if known else {}
    needs_proof = known and (is_locked(repo_root) or any(t.outcome == "passed" for t in result.report.tests))

    problems: list[str] = []
    for path, tests in blocks.items():
        text = texts[path]
        if _SCOPED_TO_SOMEONE.search(text):
            continue
        hooks = "\n".join(text[m.start():m.start() + _MOST_OF_A_HOOK] for m in _A_HOOK.finditer(text))
        if clears(hooks):
            continue
        for start, block in tests:
            if re.search(r"\bstartService\s*\(", block):
                continue
            titled = _A_DECLARED_TITLE.match(block)
            title = titled.group(1).strip() if titled else ""
            for count in _AN_EXACT_COUNT.finditer(block):
                # `expect(list.length).toBe(2)` reads the list `.length` hangs from; `expect(list).toHaveLength(2)` and
                # `expect(list).toEqual([])` read the list itself. `expect(note.id).toBe(2)` is neither.
                read = count.group("read").strip()
                of_a_length = re.fullmatch(r"(.+?)\s*\.\s*length", read, re.S)
                of_the_list = count.group("how").startswith("toHaveLength") or count.group("count") is None
                if of_the_list == bool(of_a_length):
                    continue
                route = _the_list_read_by(block, of_a_length.group(1).strip() if of_a_length else read, count.start())
                if route is None or clears(block[:count.start()]):
                    continue
                others = writers.get(route, set()) - {(path, start)}
                if not others:
                    continue
                if known:
                    messages = [m for name, m in failing.items() if title and title in name]
                    if not messages:
                        continue
                    if needs_proof and not any(_more_came_back(m, count.group("count")) for m in messages):
                        continue
                line = text.count("\n", 0, start + count.start()) + 1
                wanted = "an empty list" if count.group("count") is None else f"exactly {count.group('count')}"
                problems.append(
                    f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` expects {wanted} from the whole "
                    f"list at `{route}`, and other tests in the suite write to `{route}` as well. They all share one "
                    "service and its data for the whole run, so that count depends on what ran before it and no "
                    "product can be made to answer it. Keep only the records this test made - give them a value of "
                    "its own and `.filter` on it - and count those, or read the list before and after what the test "
                    "does and compare the two (`after.length` with `before.length + 1`; after a refused write, with "
                    "`before.length`). Keep what the assertion checks: only which records it counts changes."
                )
                break
            # A position in the whole list: what sits at it depends on what ran before, as a count does. Measured on
            # one Measure run: a test made two notes and asserted `list[0].id` was its first; earlier tests' notes
            # came first, no product could pass it, and the dispute kept it.
            for position in _A_POSITION_ASSERTED.finditer(block):
                if known and not any(title and title in name for name in failing):
                    continue
                read = position.group("read")
                route = _the_list_read_by(block, read, position.start())
                if route is None or clears(block[:position.start()]):
                    continue
                if not writers.get(route, set()) - {(path, start)}:
                    continue
                line = text.count("\n", 0, start + position.start()) + 1
                at = position.group("at") or position.group("at2")
                problems.append(
                    f"`{path.relative_to(root).as_posix()}` line {line}: `{title}` expects a record at position {at} "
                    f"of the whole list at `{route}`, and other tests in the suite write to `{route}` as well. They "
                    "all share one service and its data for the whole run, so what sits there depends on what ran "
                    "before it and no product can be made to answer it. Find this test's own records in the list - "
                    "by the id or a value only it gave them - and check their order relative to each other."
                )
                break
    return problems[:6]


#: A Python function, test or helper, at any indent; its body runs to the next one at the same indent or less.
_A_PYTHON_DEF = re.compile(r"^([ \t]*)(?:async[ \t]+)?def[ \t]+(\w+)[ \t]*\(", re.M)
#: A request that writes to a path: `client.post("/notes"`, `httpx.post(f"{base}/notes"`, `requests.put(BASE + "/notes"`.
_A_PYTHON_WRITE = re.compile(
    r"\.(?:post|put|patch)\(\s*(?:[\w.]+\s*\+\s*)?f?[\"'](?:\{[^}\"']*\})?(/[^\"'?{}]*)")
#: A request that reads one, assigned: `resp = client.get("/notes")`, `resp = await client.get("/notes", timeout=5)`,
#: `notes = client.get("/notes").json()` (its `json` group set). Only arguments that leave the list whole are allowed
#: after the path: a query string, params (by name or by position), headers, auth or cookies narrow or scope it.
_A_PYTHON_READ = re.compile(
    r"\b(\w+)\s*=\s*(?:await\s+)?[\w.]+\.get\(\s*(?:[\w.]+\s*\+\s*)?f?[\"'](?:\{[^}\"']*\})?(/[^\"'?{}]*)[\"']\s*"
    r"(?:,\s*(?:timeout|follow_redirects|allow_redirects|verify|stream)\s*=\s*[\w.]+(?:\([^()\n]*\))?\s*)*,?\s*\)"
    r"(?P<json>\.json\(\))?")
#: `assert len(notes) == 2`, `assert len(resp.json()) == 2`, `assert notes == []`, each with or without the message
#: pytest shows when it fails (`assert len(codes) == 1, f"got {codes}"`, or `, (` opening one over the next lines).
_A_PYTHON_EXACT_COUNT = re.compile(
    r"^[ \t]*assert[ \t]+(?:len\((?P<read>[\w.]+(?:\(\))?)\)[ \t]*==[ \t]*(?P<count>\d+)"
    r"|(?P<empty>[\w.]+(?:\(\))?)[ \t]*==[ \t]*\[\])[ \t]*(?:,[^\n]*)?$", re.M)
#: One value taken from each record of a list, none left out: `[n["code"] for n in resp.json()]`. A comprehension with
#: an `if`, or a second `for`, is not one.
#: A string on one line, quotes kept: `"x"`, `'x'`.
_PYTHON_STRING = re.compile(r"""(["'])(?:\\.|(?!\1)[^\\\n])*\1""")
_A_PYTHON_PROJECTION = re.compile(r"\[\s*(?P<each>[^\n]+?)\s+for\s+[\w, ()]+?\s+in\s+(?P<list>[^\n]+?)\s*\]")
#: pytest's own words for a failed comparison: `assert 3 == 2`.
_PYTHON_COMPARED = re.compile(r"\bassert (\d+) == (\d+)\b")
#: `assert notes[0]["id"] == first`, `assert resp.json()[1]["title"] == "b"`: a position counted from the start.
#: Only an equality on the record or a field of it: `is not None`, `!=` or `.keys() ==` pass for any record there.
_A_PYTHON_POSITION = re.compile(
    r"^[ \t]*assert[ \t]+(?P<read>\w+(?:\.json\(\))?)[ \t]*\[[ \t]*(?P<at>\d+)[ \t]*\]"
    r"(?:[ \t]*\[[^\]\n]+\]|\.get\([^)\n]*\))*[ \t]*==[ \t]*(?P<wanted>[^\n#]+?)[ \t]*(?:#.*)?$",
    re.M)
#: Every record of a list deleted in a loop over a read of it, so the list holds only what the test makes after it.
_PYTHON_DELETES_IN_A_LOOP = r"\bfor\s+[\w, ()]+\s+in\s+[^\n]*\.get\([^\n]*:\s*\n[^\n]*\.delete\s*\("


def _python_defs(text: str) -> dict[str, str]:
    """Each function's name and its whole text, its decorators' lines included."""
    found: dict[str, str] = {}
    marks = list(_A_PYTHON_DEF.finditer(text))
    # A class at the def's indent or less ends it as a def does: a test before a class of tests is not the class's.
    bounds = sorted([*marks, *re.finditer(r"^([ \t]*)class[ \t]+\w+", text, re.M)], key=lambda m: m.start())
    for at, mark in enumerate(marks):
        indent = len(mark.group(1).expandtabs())
        end = len(text)
        for later in (b for b in bounds if b.start() > mark.start()):
            if len(later.group(1).expandtabs()) <= indent:
                end = text.rfind("\n", 0, later.start()) + 1 or later.start()
                break
        begin = mark.start()
        while True:
            above = text.rfind("\n", 0, max(begin - 1, 0))
            line = text[above + 1:begin].strip() if begin else ""
            if not line.startswith("@"):
                break
            begin = above + 1
        found[mark.group(2)] = text[begin:end]
    return found


def _python_route_counted(block: str, read: str, at: int) -> str | None:
    """The route a counted list was read from, when the test reads it straight from one; None otherwise.

    The name's last binding before the assert decides: `notes = resp.json()` or `notes = client.get(...).json()` is the
    whole list, and anything bound after it (`notes = [n for n in notes if ...]`, `sorted(...)`) is not. One value of
    every record (`codes = [n["code"] for n in resp.json()]`) is as many as the whole list (measured on one run: a test
    asserted such a list held only its marker, found eight, and was never named).
    """
    before = block[:at]
    if read.endswith(".json()"):
        response = read.removesuffix(".json()")
    else:
        name = read.removesuffix("()")
        # Found with what strings hold blanked: a message's "; codes={codes}" is no statement binding `codes`.
        bindings = [b for b in re.finditer(
            rf"(?:^|;)[ \t]*{re.escape(name)}[ \t]*(?::[^=\n;]+)?=(?!=)[ \t]*(?P<value>[^\n;#]*?)[ \t]*(?=[;#\n]|$)",
            _PYTHON_STRING.sub(lambda s: s.group(0)[0] + " " * (len(s.group(0)) - 2) + s.group(0)[-1], before), re.M)
            if not before[b.start("value"):b.end("value")].endswith(",")]
        if not bindings:
            return None
        value = before[bindings[-1].start("value"):bindings[-1].end("value")]
        projected = _A_PYTHON_PROJECTION.fullmatch(value)
        if projected is not None and not re.search(r"\bif\b", value) and len(re.findall(r"\bfor\b", value)) == 1:
            listed = projected.group("list").strip()
            if re.fullmatch(r"\w+(?:\.json\(\))?", listed):
                return _python_route_counted(block, listed, bindings[-1].start())
            chained = _A_PYTHON_READ.fullmatch(f"{name} = {listed}")
            return chained.group(2).rstrip("/") or "/" if chained is not None and chained.group("json") else None
        chained = _A_PYTHON_READ.fullmatch(f"{name} = {value}")
        if chained is not None and chained.group("json"):
            return chained.group(2).rstrip("/") or "/"
        bound = re.fullmatch(r"(\w+)\.json\(\)", value)
        if bound is None:
            return None
        response = bound.group(1)
        before = before[:bindings[-1].start()]
    reads = [m for m in _A_PYTHON_READ.finditer(before) if m.group(1) == response and not m.group("json")]
    return reads[-1].group(2).rstrip("/") or "/" if reads else None


#: A count of every row of a table, with no condition naming the records a test made.
_A_WHOLE_TABLE_COUNT = re.compile(r"select\s+count\s*\(\s*\*\s*\)\s+from\s+[`\"\[]?(\w+)[`\"\]]?(?![^'\"\n]*\bwhere\b)", re.I)
#: What a failed equality of counts reports: `assert 19 == 0`.
_A_COUNT_TOO_HIGH = re.compile(r"assert\s+(\d+)\s*==\s*(\d+)")


def tests_that_count_every_row_of_a_shared_table(repo_root: str | Path, result: AcceptanceResult | None) -> list[str]:
    """Failed Python tests that counted every row of a table and found more than they expected.

    Every test shares one service and its data, so a whole-table count holds what the tests before it made. Measured
    on one run: `SELECT COUNT(*) FROM accounts` expected 0 after a refused signup and found 19 - four fix rounds and a
    re-planned sprint went at a product that was right. Only a test that failed with a count above the one it
    expected is named.
    """
    if result is None or not getattr(result, "ran", False):
        return []
    failing = {t.name: str(t.message or "") for t in result.report.tests if t.outcome == "failed"}
    if not failing:
        return []
    root = Path(repo_root)
    problems = []
    for path in suite_files(repo_root):
        if path.suffix.lower() != ".py":
            continue
        try:
            text = re.sub(r"^[ \t]*#.*$", "", path.read_text(encoding="utf-8", errors="replace"), flags=re.M)
        except OSError:
            continue
        for name, body in _python_defs(text).items():
            message = next((m for test, m in failing.items() if test == name or test.endswith(f"::{name}") or test.endswith(f".{name}")), None)
            counted = _A_WHOLE_TABLE_COUNT.search(body)
            high = _A_COUNT_TOO_HIGH.search(message or "")
            if message is None or not counted or not high or int(high.group(1)) <= int(high.group(2)):
                continue
            problems.append(
                f"`{path.relative_to(root).as_posix()}`: `{name}` counts every row of `{counted.group(1)}` and expects "
                f"{high.group(2)}, but the suite's other tests write to the same store and it found {high.group(1)} - no "
                "product can make that count come out. Count only the records this test made (a value of its own in a "
                "`WHERE`), or compare with a count it read first."
            )
    return problems[:6]


def python_tests_that_count_a_list_other_tests_write_to(
    repo_root: str | Path, result: AcceptanceResult | None = None
) -> list[str]:
    """`tests_that_count_a_list_other_tests_write_to` for a suite written in Python, with the same rules.

    Measured on one run: a pytest suite created one note in one test, two in the next, and asserted the list held
    exactly 2; it held 3, and two fix stages over half an hour went at a product that was right. The check read only
    JavaScript suites.
    """
    from app.acceptance.requests import _A_SHARED_SERVICE  # noqa: PLC0415 - requests imports this module

    found = contract.the_pack(repo_root)
    if found is None or getattr(found[0], "kind", "") not in _A_SHARED_SERVICE:
        return []
    root = Path(repo_root)
    files: dict[Path, dict[str, str]] = {}
    stripped: dict[Path, str] = {}
    for path in suite_files(repo_root):
        if path.suffix.lower() != ".py":
            continue
        try:
            text = re.sub(r"^[ \t]*#.*$", "", path.read_text(encoding="utf-8", errors="replace"), flags=re.M)
        except OSError:
            continue
        files[path], stripped[path] = _python_defs(text), text
    helpers = {name: body for defs in files.values() for name, body in defs.items() if not name.startswith("test")}

    by_helper: dict[str, set[str]] = {}

    def writes(block: str, seen: frozenset[str] = frozenset()) -> set[str]:
        routes = {m.group(1).rstrip("/") or "/" for m in _A_PYTHON_WRITE.finditer(block)}
        for name, body in helpers.items():
            if name not in seen and re.search(rf"(?<![.\w]){re.escape(name)}\s*\(", block):
                if name not in by_helper:
                    by_helper[name] = writes(body, seen | {name})
                routes |= by_helper[name]
        return routes

    def clears(block: str) -> bool:
        return bool(re.search(_A_CLEARING_CALL, block, re.I) or re.search(_PYTHON_DELETES_IN_A_LOOP, block, re.I))

    def made_at(block: str, route: str) -> list[str] | None:
        """Each line of the block that makes one record at the route, in order; None when one runs in a loop."""
        lines = block.splitlines()
        made: list[str] = []
        for at, line in enumerate(lines):
            posts = [m for m in re.finditer(r"\.post\(", line) if any(
                (w.group(1).rstrip("/") or "/") == route for w in _A_PYTHON_WRITE.finditer(line[m.start():]))]
            called = [h for h in helpers if re.search(rf"(?<![.\w]){re.escape(h)}\s*\(", line)
                      and route in writes(helpers[h], frozenset({h}))]
            if not posts and not called:
                continue
            indent = len(line) - len(line.lstrip())
            if any(re.match(r"[ \t]*(?:async[ \t]+)?(?:for|while)\b", above) and len(above) - len(above.lstrip()) < indent
                   for above in lines[:at]):
                return None
            made.append(line)
        return made

    def signature_left_out(block: str) -> str:
        """The block without its decorators and its `def` line: a test's name says nothing about what it does."""
        return re.sub(r"\A(?:[ \t]*@[^\n]*\n)*[^\n]*\bdef[ \t]+\w+[^\n]*\n?", "", block, count=1)

    def line_of(path: Path, body: str, at: int) -> int:
        """The line, in the file as written, of an offset into a test's text (comments are blanked, never removed)."""
        return stripped[path].count("\n", 0, max(stripped[path].find(body), 0) + at) + 1

    def failed(test: str, name: str) -> bool:
        """Whether a reported test is this function: `test_x`, `mod.test_x`, `file::test_x`, `test_x[case]`."""
        test = re.sub(r"\[.*\]$", "", test)
        return test == name or test.endswith(("." + name, "::" + name))

    tests = {(path, name): body for path, defs in files.items() for name, body in defs.items() if name.startswith("test")}
    writers: dict[str, set[tuple[Path, str]]] = {}
    for key, body in tests.items():
        for route in writes(body):
            writers.setdefault(route, set()).add(key)

    known = result is not None and result.ran and bool(result.report.tests)
    failing = {t.name: t.message for t in result.report.tests if t.outcome == "failed"} if known else {}
    needs_proof = known and (is_locked(repo_root) or any(t.outcome == "passed" for t in result.report.tests))

    problems: list[str] = []
    for (path, name), body in tests.items():
        fixtures = "\n".join(b for b in files[path].values() if "fixture" in b.split("def", 1)[0])
        if _SCOPED_TO_SOMEONE.search(body) or clears(fixtures):
            continue
        for count in _A_PYTHON_EXACT_COUNT.finditer(body):
            read = count.group("read") or count.group("empty")
            route = _python_route_counted(body, read, count.start())
            if route is None or clears(signature_left_out(body[:count.start()])):
                continue
            if not writers.get(route, set()) - {(path, name)}:
                continue
            if known:
                messages = [m for test, m in failing.items() if failed(test, name)]
                if not messages:
                    continue
                wanted_count = count.group("count")
                if needs_proof and not any(
                    wanted_count is not None and int(wanted) == int(wanted_count) and int(got) > int(wanted)
                    for m in messages for got, wanted in _PYTHON_COMPARED.findall(m)
                ):
                    continue
            line = line_of(path, body, count.start())
            wanted = "an empty list" if count.group("count") is None else f"exactly {count.group('count')}"
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: `{name}` expects {wanted} from the whole list at "
                f"`{route}`, and other tests in the suite write to `{route}` as well. They all share one service and "
                "its data for the whole run, so that count depends on what ran before it and no product can be made to "
                "answer it. Keep only the records this test made - give them a value of its own and filter on it - "
                "and count those, or read the list before and after what the test does and compare the two "
                "(`len(after) == len(before) + 1`; after a refused write, `len(after) == len(before)`). Keep what "
                "the assertion checks: only which records it counts changes."
            )
            break
        # A position in the whole list, as `tests_that_count_a_list_other_tests_write_to` reads it in JavaScript.
        # Named only when the record expected there is traced to one this test made at that route, and neither order
        # of the list can put it there: oldest first, other tests' records come before it; newest first, the record
        # at position i is the one this test made (i+1)th from last. What cannot be traced is left alone.
        for position in _A_PYTHON_POSITION.finditer(body):
            read, at, wanted = position.group("read"), int(position.group("at")), position.group("wanted").strip()
            route = _python_route_counted(body, read, position.start())
            if route is None or clears(signature_left_out(body[:position.start()])):
                continue
            if not writers.get(route, set()) - {(path, name)}:
                continue
            made = made_at(signature_left_out(body[:position.start()]), route)
            if not made:
                continue
            literal = re.fullmatch(r"""[rbuf]?(["'])(.+)\1""", wanted)
            bound = None if literal else re.fullmatch(r"([A-Za-z_]\w*)(?:\[[^\]]+\]|\.\w+)*", wanted)
            if literal:
                quoted = (f'"{literal.group(2)}"', f"'{literal.group(2)}'")
                which = [i for i, line in enumerate(made) if any(q in line for q in quoted)]
            elif bound:
                which = [i for i, line in enumerate(made)
                         if re.match(rf"[ \t]*{re.escape(bound.group(1))}[ \t]*=(?!=)", line)]
            else:
                which = []
            if len(which) != 1 or which[0] == len(made) - 1 - at:
                continue
            if known:
                messages = [m for test, m in failing.items() if failed(test, name)]
                if not messages:
                    continue
                # Once the product answers, only a failure that reached the position counts: one that stopped
                # earlier (a status, a write) is the product's to answer for. A name's value is not in pytest's
                # message, so it is left alone then.
                if needs_proof and not (literal and any(repr(literal.group(2)) in m for m in messages)):
                    continue
            line = line_of(path, body, position.start())
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: `{name}` expects a record at position "
                f"{position.group('at')} of the whole list at `{route}`, and other tests in the suite write to `{route}` "
                "as well. They all share one service and its data for the whole run, so what sits there depends on "
                "what ran before it and no product can be made to answer it. Find this test's own records in the "
                "list - by the id or a value only it gave them - and check their order relative to each other."
            )
            break
    return problems[:6]


def tests_that_hold_a_summary_of_a_shared_store_exactly(repo_root: str | Path, result: AcceptanceResult | None = None) -> list[str]:
    """Python tests that hold a summary of the whole store (an entry other tests also write, a total, the whole object
    or its keys) to exact values while every test writes to that store (LF.2068); `whole_store_summaries` says how."""
    from app.acceptance import whole_store_summaries  # noqa: PLC0415 - it reads this module's Python readers

    return whole_store_summaries.findings(repo_root, result)


#: A test's declaration, not a regular expression's `.test(`: that would cut a test in two where it reads the file.
_A_TEST_DECLARED = re.compile(r"(?<![.\w$])(?:test|it)(?:\.(?:only|fixme|fail|slow))?\s*\(")
_A_DECLARED_TITLE = re.compile(r"""(?:test|it)(?:\.\w+)?\s*\(\s*['"`]([^'"`]*)['"`]""")
#: A comment's whole line: what it reads is not read.
_A_COMMENT_LINE = re.compile(r"^[ \t]*(?://|#).*$", re.M)
#: What reads a file's text. Not `existsSync`, `statSync` or `accessSync`: that a kept file is there, or may be run, is
#: true on every product.
_A_TEXT_READ = re.compile(r"\b(?:readFile(?:Sync)?|createReadStream)\s*\(")
_A_PYTHON_OPEN = re.compile(r"(?<![.\w])open\s*\(")
_A_PYTHON_READ_ON = re.compile(r"\.(?:read_text|read_bytes|open)\s*\(")
_A_JS_ASSERTION = re.compile(r"\b(?:expect(?:\.soft)?|assert(?:\.\w+)?)\s*\(")
_A_PYTHON_ASSERTION_LINE = re.compile(r"^[ \t]*assert\b", re.M)
_AN_ASSIGNMENT = re.compile(r"(?:^|(?<=[\s;{(]))(?:(?:const|let|var)\s+)?([A-Za-z_$][\w$]*)(?:[ \t]*:[ \t]*[\w<>\[\]| ]+?)?[ \t]*=(?![=>])", re.M)
_A_WITH_AS = re.compile(r"^[ \t]*with\s+(.+?)\s+as\s+(\w+)\s*:", re.M)
#: In a path's expression: a string, or a name that is not called or looked into (`path.join`, `process.env`).
_A_PATH_PIECE = re.compile(
    r"""(['"`])((?:\\.|(?!\1).)*)\1|(?<![\w.$])([A-Za-z_$][\w$]*)(?![\w$]*\s*[.(\['"`])""", re.S)
_A_NAME_IN_A_STRING = re.compile(r"\$?\{([A-Za-z_$][\w$]*)\}")
#: The longest expression followed; a quote a regular expression left open must not swallow the file.
_MOST_EXPRESSION = 2000


def _expression_at(text: str, at: int, stops: str) -> str:
    """`text` from `at` to the first of `stops` outside brackets and strings, or the bracket that closes around it."""
    while at < len(text) and text[at] in " \t\n":
        at += 1
    depth, quote, here, end = 0, "", at, min(len(text), at + _MOST_EXPRESSION)
    while here < end:
        character = text[here]
        if quote:
            if character == "\\":
                here += 1
            elif character == quote:
                quote = ""
        elif character in "'\"`":
            quote = character
        elif character in "([{":
            depth += 1
        elif character in ")]}":
            if not depth:
                break
            depth -= 1
        elif not depth and character in stops:
            break
        here += 1
    return text[at:here]


def _assignments(text: str) -> dict[str, str]:
    """{name: the expression last assigned to it} in `text`, a `with ... as name` among them."""
    found = {m.group(1): _expression_at(text, m.end(), ";\n") for m in _AN_ASSIGNMENT.finditer(text)}
    found.update({m.group(2): m.group(1) for m in _A_WITH_AS.finditer(text)})
    return found


def _path_parts(expression: str, defined: dict[str, str], seen: tuple[str, ...] = ()) -> list[str]:
    """The folders and file `expression` names, following each name it uses to what was assigned to it."""
    parts: list[str] = []

    def named(name: str) -> None:
        if name in defined and name not in seen:
            parts.extend(_path_parts(defined[name], defined, (*seen, name)))

    for match in _A_PATH_PIECE.finditer(expression):
        if match.group(3) is not None:
            named(match.group(3))
            continue
        for at, piece in enumerate(_A_NAME_IN_A_STRING.split(match.group(2))):
            if at % 2:
                named(piece)
            else:
                parts.extend(part for part in re.split(r"[\\/]", piece) if part not in ("", ".", ".."))
    return parts


def _the_kept_file_named(parts: list[str], kept: frozenset[str]) -> str | None:
    """The kept file a path names, by its whole tail: `fixtures/start.sh` is not the kept `start.sh`."""
    for path in kept:
        mine = path.split("/")
        if parts and (mine[-len(parts):] == parts or (len(mine) > 1 and parts[-len(mine):] == mine)):
            return mine[-1]
    return None


def _the_kept_file_read(text: str, defined: dict[str, str], kept: frozenset[str], python: bool) -> str | None:
    """The kept file whose text `text` reads, else None."""
    arguments = [_expression_at(text, m.end(), ",;") for m in (_A_PYTHON_OPEN if python else _A_TEXT_READ).finditer(text)]
    if python:
        for match in _A_PYTHON_READ_ON.finditer(text):
            start = match.start()
            while start:
                character = text[start - 1]
                if character in ")]":
                    closing, opening, depth = character, "(" if character == ")" else "[", 0
                    while start:
                        start -= 1
                        depth += (text[start] == closing) - (text[start] == opening)
                        if not depth:
                            break
                elif character.isalnum() or character in "_.":
                    start -= 1
                else:
                    break
            arguments.append(text[start:match.start()])
    return next((name for name in (_the_kept_file_named(_path_parts(a, defined), kept) for a in arguments) if name), None)


def _a_kept_file_s_text_asserted(block: str, before_the_tests: str, kept: frozenset[str], python: bool) -> str | None:
    """The kept file whose text the test `block` asserts on, directly or through the variables holding it; else None."""
    defined = {**_assignments(before_the_tests), **_assignments(block)}
    holding: dict[str, str] = {}
    for name, expression in defined.items():
        read = _the_kept_file_read(expression, defined, kept, python)
        if read:
            holding[name] = read
    for _ in defined:  # what is made from the text holds it too: `script.split("\n")`, `f.read()`
        more = {
            name: next(holding[held] for held in holding if re.search(rf"(?<![\w$.]){re.escape(held)}\b", expression))
            for name, expression in defined.items()
            if name not in holding and any(re.search(rf"(?<![\w$.]){re.escape(held)}\b", expression) for held in holding)
        }
        if not more:
            break
        holding.update(more)
    asserted = (
        [_expression_at(block, m.end(), "\n") for m in _A_PYTHON_ASSERTION_LINE.finditer(block)] if python
        else [_expression_at(block, m.end(), "") for m in _A_JS_ASSERTION.finditer(block)]
    )
    for assertion in asserted:
        direct = _the_kept_file_read(assertion, defined, kept, python)
        if direct:
            return direct
        for name, read in holding.items():
            if re.search(rf"(?<![\w$.]){re.escape(name)}\b", assertion):
                return read
    return None


def tests_that_assert_a_kept_file_s_text(repo_root: str | Path, result: AcceptanceResult | None = None) -> list[str]:
    """Tests that read a file the harness keeps and assert what it contains: its text is not the product's to change.

    Measured on one run: a test read `./start.sh` and expected it to match `/DATA_DIR/`; the harness's start file
    reads nothing but its service, and `contract.enforce` puts it back before every run, so the test failed on every
    product and no fixer could reach it. The criterion such a test is for is proven by what the service does when
    started through the kept file - it answers on `PORT`, keeps its data under `DATA_DIR` - which the suite's own
    server already shows.
    """
    kept = contract.kept_paths(repo_root)
    if not kept:
        return []
    # Only a test that fails: one that passes against the kept file proves nothing, but costs nothing either, and
    # measured on one run a green suite was reopened for it, QA spent three rounds, and locked with it as it was.
    failing = ({t.name for t in result.report.tests if t.outcome == "failed"}
               if result is not None and result.ran and result.report.tests else None)
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        python = path.suffix.lower() == ".py"
        if not python and path.suffix.lower() not in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        text = _A_COMMENT_LINE.sub("", text)
        starts = [m.start() for m in (_A_PYTHON_TEST if python else _A_TEST_DECLARED).finditer(text)]
        before_the_tests = text[:starts[0]] if starts else ""
        for at, start in enumerate(starts):
            block = text[start:starts[at + 1] if at + 1 < len(starts) else len(text)]
            if failing is not None:
                titled = (_A_PYTHON_TEST if python else _A_DECLARED_TITLE).match(block)
                title = titled.group(1).strip() if titled else ""
                if not title or not any(title in name for name in failing):
                    continue
            name = _a_kept_file_s_text_asserted(block, before_the_tests, kept, python)
            if name is None:
                continue
            line = text.count("\n", 0, start) + 1
            problems.append(
                f"`{path.relative_to(root).as_posix()}` line {line}: the test reads `{name}` and asserts what it "
                f"contains. The harness keeps that file and puts it back before every run, so its text is not the "
                "product's to change and the test cannot pass on any product. Test what the file does instead, by "
                "reaching the running service - it answers on the suite's address and keeps its data under `DATA_DIR` "
                "- not by reading the file. That the file exists, may be run or starts the service can stay."
            )
    return problems[:6]


#: A call that signs a user in with a literal username: `_signin(base_url, "ana", "pw")`, `logIn(request, 'ana', 'pw')`.
_A_SIGN_IN_AS = re.compile(
    r"""\b\w*(?:sign_?in|log_?in|authenticate|obtain_?token|get_?token)\w*\s*\(\s*(?:[A-Za-z_][\w.]*\s*,\s*)?(['"`])([^'"`\n]+)\1""",
    re.I,
)
#: Anything that creates a user.
_CREATES_A_USER = re.compile(r"sign_?up|register|create_?(?:user|account)|/users\b|/accounts\b", re.I)
#: A block that expects a refusal: signing in as someone unknown is the point of it.
_EXPECTS_A_REFUSAL = re.compile(r"\b40[0134]\b|\b422\b|toBeGreaterThanOrEqual\(\s*400|>=\s*400")


def tests_that_sign_in_as_nobody(repo_root: str | Path) -> list[str]:
    """Tests that sign in as a user the suite never creates: refused on every product that checks credentials.

    Measured on two runs of the held-out family: QA wrote tests that signed in as `ac3user` through a helper and
    never signed that user up, here or in any fixture. Every product answered 401, the test round raised the tests
    as product defects, and a fix round and a dispute were spent before QA was sent back; in the second run seven
    tests had the fault. Found by its shape: a test that signs in with a literal username, mentions no sign-up or
    registration anywhere, expects no refusal, and whose username appears nowhere else in the suite (so no fixture
    seeds it).
    """
    root = Path(repo_root)
    texts: dict[Path, str] = {}
    for path in suite_files(repo_root):
        if path.suffix.lower() not in (".py", ".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"):
            continue
        try:
            texts[path] = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    everything = "\n".join(texts.values())
    problems: list[str] = []
    for path, text in texts.items():
        python = path.suffix.lower() == ".py"
        starts = [m.start() for m in (_A_PYTHON_TEST if python else _A_TEST_CALL).finditer(text)]
        for at, start in enumerate(starts):
            block = text[start:starts[at + 1] if at + 1 < len(starts) else len(text)]
            if _CREATES_A_USER.search(block) or _EXPECTS_A_REFUSAL.search(block):
                continue
            for match in _A_SIGN_IN_AS.finditer(block):
                name = match.group(2)
                if name.startswith("/") or not name.strip():
                    continue
                signing_in = sum(1 for m in _A_SIGN_IN_AS.finditer(everything) if m.group(2) == name)
                if everything.count(match.group(1) + name + match.group(1)) > signing_in:
                    continue  # the name is used somewhere that is not a sign-in: a fixture or a call may create it
                line = text.count("\n", 0, start + match.start()) + 1
                problems.append(
                    f"`{path.relative_to(root).as_posix()}` line {line}: the test signs in as `{name}`, a user nothing "
                    "in the suite creates. Every test starts from an empty product, so the sign-in is refused on every "
                    "product that checks credentials. Create the user first, through the product as a person would, "
                    "and sign in as that user."
                )
                break
    return problems[:6]


def is_an_acceptance_run(repo_root: str | Path, entry: Any) -> bool:
    """Whether a ledger entry is a run of the locked acceptance suite.

    The suite runs red by design until the last sprint: it holds every
    criterion, and a sprint delivers some of them. Checks that read the
    ledger's last test run as "the sprint's suite" must leave these runs to the
    acceptance gate, which judges them criterion by criterion. One run's first
    sprint was sent back three times, and escalated, because the last run in
    the ledger was the acceptance suite failing on later sprints' criteria.
    """
    if not is_locked(repo_root):
        return False
    argv = [str(part) for part in (entry.get("command") if isinstance(entry, dict) else None) or []]
    if not argv:
        return False
    command = _command(repo_root)
    if command is not None and argv == [str(part) for part in command[0]]:
        return True
    where = location(repo_root)
    if where is None:
        return False
    acceptance_dir = where[1].strip("/")
    return any(
        part.rstrip("/").endswith(acceptance_dir) or f"{acceptance_dir}/" in part
        for part in argv[1:]
    )


def _the_project_dir(repo_root: str | Path) -> Path | None:
    found = location(repo_root)
    return (Path(repo_root) / found[0]) if found and found[0] else None


def page_load_problems(repo_root: str | Path) -> list[str]:
    """What the page itself reported when the page check loaded it - console errors, uncaught errors; [] for none."""
    try:
        from app.stacks.packs._javascript import PAGE_LOAD_REPORT

        project = _the_project_dir(repo_root)
        if project is None:
            return []
        data = json.loads((project / PAGE_LOAD_REPORT).read_text(encoding="utf-8"))
        return [str(item) for item in (data.get("problems") or []) if str(item).strip()][:8]
    except (OSError, ValueError, AttributeError):
        return []


def what_the_criteria_s_tests_printed(repo_root: str | Path, tags: Any) -> dict[str, str] | None:
    """The failing tests of the criteria `tags` names, with what each printed, from the suite's last run; else None.

    For a fixer of a failing criterion. Measured on one run: the fixer of "[AC-5] Delete a note" was shown, as the
    machine's own output to believe, a run of two other criteria's tests that a different stage had made.
    """
    wanted = [t for t in tags or () if str(t).startswith(("AC-", "CR-"))]
    if not wanted:
        return None
    found = last_result(repo_root)
    failing = []
    for tag in wanted:
        entry = (found.get("criteria") or {}).get(tag) or (found.get("change_requests") or {}).get(tag) or {}
        failing += [t for t in entry.get("tests") or [] if t.get("outcome") == "failed"]
    if not failing:
        # No test of it failed because none ran (HR2.fix.6): the suite's own account - the product did not start, a
        # file would not load - is what defines the defect, not another stage's last command.
        problem = str(found.get("problem") or "").strip()
        if problem:
            return {"command": "the acceptance suite's last run", "output": problem[:6000],
                    "title": "What the suite's last run printed"}
        return None
    names = list(dict.fromkeys(str(t.get("name") or "") for t in failing))
    output = "\n\n".join(f"{t.get('name')}:\n{t.get('message') or '(no message)'}" for t in failing)
    # What the page said when it loaded. Measured on one run: its own script never loaded ("Failed to load module
    # script ... MIME type of text/css"), the page check recorded it, and six fixers of the failing page tests,
    # never shown it, each guessed at why a link was not visible.
    reported = page_load_problems(repo_root)
    if reported:
        output += "\n\nWhen the page itself loaded, it reported:\n" + "\n".join(f"- {item}" for item in reported)
    return {"command": "the acceptance suite's last run: " + ", ".join(names), "output": output,
            "title": "What its failing tests printed"}


#: How a unit-test defect opens (`_raise_defects_from_report`): only those get the unit report's failures.
_A_UNIT_TEST_DEFECT = re.compile(r"^\s*The unit tests fail\b", re.I)
MOST_UNIT_FAILURES_SHOWN = 8


def what_the_unit_tests_printed(repo_root: str | Path, description: str, caught_by: str = "") -> dict[str, str] | None:
    """For a unit-test defect: its failing tests and what each printed, from the last unit report; else None.

    The tests the description names, or every failing one when it names none (at most eight). Measured on 2026-11-07:
    521 of 625 fixer requests were shown "the last failing command" - perhaps another defect's - and LF.607 covered
    acceptance criteria only. The JUnit report holds each failing test's message on every stack.
    """
    try:
        found = contract.the_pack(repo_root)
        where = location(repo_root)
        if found is None or where is None or not found[0].unit_report:
            return None
        # A defect the unit command caught, whatever its opening words (HR2.fix.6: test-round fixers were shown the
        # last command 76 times to their own tests 9).
        unit_command = " ".join(getattr(found[0], "unit_test", ()) or ())
        caught_by_the_unit_command = bool(unit_command) and unit_command in str(caught_by or "")
        if not _A_UNIT_TEST_DEFECT.search(str(description or "")) and not caught_by_the_unit_command:
            return None
        from app.acceptance import junit

        report = junit.read(Path(repo_root) / where[0] / found[0].unit_report)
    except Exception:  # noqa: BLE001 - the fixer falls back to the last failing command
        return None
    failing = [t for t in report.tests if t.outcome == "failed"]
    if not failing:
        return None
    named = [t for t in failing if str(t.name or "").split("::")[-1].split(".")[-1] in str(description)]
    shown = (named or failing)[:MOST_UNIT_FAILURES_SHOWN]
    output = "\n\n".join(f"{t.name}:\n{(t.message or '(no message)').strip()}" for t in shown)
    return {"command": "the unit tests' last run: " + ", ".join(str(t.name) for t in shown), "output": output,
            "title": "What its failing tests printed"}


def last_result(repo_root: str | Path) -> dict[str, Any]:
    try:
        return json.loads((Path(repo_root) / RESULT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}



_SAYS_IT_FAILS = re.compile(r"\b(fails?|failing|failed|does not pass|cannot pass)\b", re.IGNORECASE)


def open_problems_still_true(repo_root: str | Path, problems: list[str]) -> list[str]:
    """The lock's open problems less those the latest measurement contradicts, and less the review's praise.

    A note that a named test fails is no longer true once that test passes: shipping it reads as a broken
    product when the suite ran green. A note naming any test still failing, or about a test's strength
    rather than its outcome, is kept. A review remark that asks for no change ("This is a strong test", "No issue
    here") is no open problem (LF.2155, `app.delivery_notes.is_a_finding`).
    """
    from app.delivery_notes import is_a_finding

    problems = [problem for problem in problems if is_a_finding(str(problem))]
    outcomes: dict[str, str] = {}
    for criterion in (last_result(repo_root).get("criteria") or {}).values():
        for test in (criterion or {}).get("tests") or []:
            name = str((test or {}).get("name") or "").strip()
            if len(name) >= 12:
                outcomes[name] = str(test.get("outcome") or "")
    kept = []
    for problem in problems:
        text = str(problem)
        named = [name for name in outcomes if name in text]
        if (named and _SAYS_IT_FAILS.search(text)
                and all(outcomes[name] == "passed" for name in named)):
            continue
        kept.append(problem)
    return kept

# --- change requests ----------------------------------------------------------

def add_change_request(repo_root: str | Path, text: str) -> str:
    """Record a requested change as CR-n, to be proven by its own test."""
    state = _state(repo_root)
    requests: dict[str, str] = dict(state.get("change_requests") or {})
    change_id = f"CR-{len(requests) + 1}"
    requests[change_id] = text.strip()
    state["change_requests"] = requests
    _save_state(repo_root, state)
    return change_id


def change_requests(repo_root: str | Path) -> dict[str, str]:
    return dict(_state(repo_root).get("change_requests") or {})


#: The fewest failing tests that make one identical message a measurement of the suite rather than a coincidence.
FEWEST_IDENTICAL_FAILURES = 5
#: A message shorter than this says too little to be found in a file and mean anything.
_FEWEST_WORDS_IN_THE_MESSAGE = 3
#: Larger files in the product are not read for the message.
_MOST_PRODUCT_FILE_BYTES = 512_000
#: What a run leaves in the project rather than what the product is made of: a report quotes every failure.
_LEFT_BY_A_RUN = frozenset({".xml", ".log", ".html"})
#: A failure's own line, as runners print it: `RuntimeError: ...`, `Error: ...`, with a place or a marker before it.
_AN_ERROR_LINE = re.compile(r"^(?:E\s+)?(?:[^\s:]+:\d+(?::\d+)?:?\s+)?(?P<kind>[\w.$]*(?:Error|Exception)\w*)(?: \[\w+\])?:\s*(?P<said>.+)$")
#: A message about what the product did or did not do: its reply, its connection, its time, or something that failed.
#: A setup helper's message about the product is the product's fault in the suite's words. What is left says of the
#: suite's own state that something was never set.
_SPEAKS_OF_THE_PRODUCT = re.compile(
    r"\b(?:answer\w*|respon[ds]\w*|repl(?:y|ies|ied)|status|unreachable|reach\w*|time[sd]?[ -]?out|in time|within|wait\w*|"
    r"ready|connect\w*|refused|reset|unavailable|health\w*|fail\w*|could not|cannot|can't|unable|crash\w*|exit\w*|died|"
    r"stopped|errors?|invalid|rejected|denied|unauthori[sz]ed|forbidden)\b", re.I)
#: A line that raises, in the languages' own words; an assertion's message is the test checking, and is not here.
_RAISES = re.compile(r"\b(?:raise|throw|panic!?|bail!?|\w*Fatal\w*)\b|\w*(?:Error|Exception)\s*\(")
_AN_ASSERTION = re.compile(r"\b(?:assert\w*|expect(?:\.poll)?\w*|\w*\.fail|fail)\s*\(|\bassert\b")
#: Reading what the product answered, on or just above the line that raises.
_READS_A_REPLY = re.compile(r"\b(?:status\w*|response|resp|res|reply|answer|fetch\w*|urlopen|ok|json)\b", re.I)
_ONLY_COMMENTARY = re.compile(r"""^\s*(?:#|//|/\*|\*|["'`])""")


def _what_it_says(message: str) -> str:
    """The words a failure says, without its kind or what the harness added; "" for an assertion's."""
    said = str(message or "").split(_PAGE_MARK, 1)[0].split(_SERVICE_ERRORS_MARK, 1)[0]
    lines = [line.strip() for line in said.splitlines() if line.strip()]
    for line in lines:
        found = _AN_ERROR_LINE.match(line)
        if found:
            return "" if found.group("kind").lower().startswith("assert") else found.group("said").strip()
    return lines[0] if lines else ""


def _the_suite_file_that_raises(repo_root: str | Path, said: str) -> tuple[str, int] | None:
    """The suite's file and line raising exactly `said`, a whole literal, before reading any reply; None when none does."""
    root = Path(repo_root)
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace").replace("\\'", "'").replace('\\"', '"')
        except OSError:
            continue
        lines = text.splitlines()
        for at, line in enumerate(lines):
            start = line.find(said)
            if start < 1 or line[start - 1] not in "'\"`" or line[start + len(said):start + len(said) + 1] not in ("'", '"', "`"):
                continue
            kept = [item for item in lines[max(0, at - 3):at] if item.strip() and not _ONLY_COMMENTARY.match(item)]
            raising = _RAISES.search(line) or (kept and _RAISES.search(kept[-1]))
            near = " ".join([*kept[-2:], line.replace(said, "")])
            if raising and not _AN_ASSERTION.search(near) and not _READS_A_REPLY.search(near):
                return path.relative_to(root).as_posix(), at + 1
    return None


#: How many lines bringing in a helper a finding quotes; the rest are counted.
_MOST_LINES_BRINGING_IN_A_HELPER = 8


def _the_lines_that_bring_in(repo_root: str | Path, helper: str) -> list[str]:
    """Each line of the suite's other files naming the helper's file, as `path:line: text`. Never raises.

    By the file's name, in whatever words a language brings a file in with, so nothing here knows a language. The
    name alone over-reads a line that merely mentions it, which a reader can see in the line quoted.
    """
    root = Path(repo_root)
    names_it = re.compile(rf"(?<![\w-]){re.escape(Path(helper).stem)}(?![\w-])")
    found: list[str] = []
    for path in suite_files(repo_root):
        relative = path.relative_to(root).as_posix()
        if relative == helper:
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        found += [f"{relative}:{at}: {line.strip()[:120]}" for at, line in enumerate(lines, start=1)
                  if names_it.search(line) and not _ONLY_COMMENTARY.match(line)]
    return found


def _how_the_helper_is_brought_in(repo_root: str | Path, helper: str) -> str:
    """The sentence quoting the lines that bring the helper in, or saying that none does."""
    lines = _the_lines_that_bring_in(repo_root, helper)
    if not lines:
        return f" No other file of the suite names `{Path(helper).name}`."
    shown = "; ".join(f"`{line}`" for line in lines[:_MOST_LINES_BRINGING_IN_A_HELPER])
    more = len(lines) - _MOST_LINES_BRINGING_IN_A_HELPER
    return f" The suite's other files name it at: {shown}" + (f"; and {more} more." if more > 0 else ".")


def _the_product_says(repo_root: str | Path, said: str) -> bool:
    """Whether `said` is written in the project outside its suite and what a run leaves there."""
    where = location(repo_root)
    project = Path(repo_root) / (where[0] if where else "")
    the_suite = {path.resolve() for path in suite_files(repo_root)}
    report = _the_report(repo_root)
    for relative in _the_product_s_files(project):
        path = project / relative
        if (path.resolve() in the_suite or path == report or path.suffix.lower() in _LEFT_BY_A_RUN
                or set(Path(relative).parts) & _NOT_THE_SUITE):
            continue
        try:
            if path.stat().st_size <= _MOST_PRODUCT_FILE_BYTES and said in path.read_text(encoding="utf-8", errors="replace"):
                return True
        except OSError:
            continue
    return False


def _one_message_of_the_suite_s_own(repo_root: str | Path, messages: Sequence[str], passed: int, problem: str) -> tuple[str, str]:
    """(the one message, the suite's file raising it) when no test passed and all failed with it; ("", "") otherwise."""
    if passed or problem or len(messages) < FEWEST_IDENTICAL_FAILURES:
        return "", ""
    if any(_SERVICE_ERRORS_MARK in message for message in messages):
        return "", ""  # the product was reached: it logged an error while a test ran
    said = {_what_it_says(message) for message in messages}
    only = next(iter(said)) if len(said) == 1 else ""
    if (len(only.split()) < _FEWEST_WORDS_IN_THE_MESSAGE or _NEVER_STARTED.search(only) or _THE_SERVICE_WAS_GONE.search(only)
            or _SPEAKS_OF_THE_PRODUCT.search(only)):
        return "", ""
    helper = _the_suite_file_that_raises(repo_root, only)
    if not helper or _the_product_says(repo_root, only):
        return "", ""
    return only, helper


def a_message_of_the_suite_s_own(repo_root: str | Path, result: Any) -> bool:
    """Whether this run has the shape `the_suite_failed_in_its_own_words` needs the start's evidence for. Never raises."""
    try:
        tests = list(getattr(getattr(result, "report", None), "tests", None) or ())
        return bool(_one_message_of_the_suite_s_own(
            repo_root, [str(t.message or "") for t in tests if t.outcome == "failed"],
            sum(t.outcome == "passed" for t in tests), str(getattr(result, "problem", "") or ""))[0])
    except Exception:  # noqa: BLE001 - no finding, as before
        logger.debug("Could not read the failures for a message of the suite's own", exc_info=True)
        return False


def _the_finding(repo_root: str | Path, messages: Sequence[str], passed: int, problem: str, server_log: str, runtime: Sequence[Any]) -> list[str]:
    """The one finding of `the_suite_failed_in_its_own_words`, from what either form of a measurement holds."""
    from app.acceptance import start_output

    said, raised_at = _one_message_of_the_suite_s_own(repo_root, messages, passed, problem)
    if not said or runtime:
        return []
    helper, line = raised_at
    # The product's own start ran on, and it logged no error of its own during the suite: a product that cannot start,
    # or that answered with errors, is the product's, however the suite words it.
    started = start_output.in_text(server_log)
    if start_output.STILL_RUNNING not in started or str(server_log).replace(started, "").strip():
        return []
    return [
        f"`{helper}` at line {line} raises the one message all {len(messages)} failing tests failed with: \"{said}\". "
        f"{_how_the_helper_is_brought_in(repo_root, helper).strip()} No test passed, "
        "those words are written in the suite's own files and nowhere in the product, and the product kept running when "
        "the harness started it with its own start command. So no test reached the product, and what the tests assert "
        "has not been tried. Look at how the suite's helpers are loaded and shared between its files: a test may be "
        "reading a separate copy of a helper, or state its setup never gave it. Fix that without changing what any test "
        "asserts."
    ]


def the_suite_failed_in_its_own_words(repo_root: str | Path, result: Any) -> list[str]:
    """The finding when every failing test failed in one message of the suite's own and none reached the product; [].

    Measured on one run: all 46 locked tests failed with one sentence raised by a helper of the suite, from a second
    copy of its module with empty state. The review locked it, a dispute judged only what the tests assert, and fixers
    who may not edit the suite spent over 45 minutes. All of these must hold, so that a product at fault stays the
    product's: enough failures, no pass, one message that is a whole literal raised (not asserted) in the suite before
    any reply is read, absent from the product, not speaking of an answer, a connection, a wait or a failure; no error
    logged by the service; and the harness's own start of the product (`start_output`) still running at its limit.

    Not before a first lock: nothing is built, and a right suite's own setup says the same of a product that is not
    there. Never raises.
    """
    try:
        tests = list(getattr(getattr(result, "report", None), "tests", None) or ())
        return _the_finding(
            repo_root, [str(t.message or "") for t in tests if t.outcome == "failed"],
            sum(t.outcome == "passed" for t in tests), str(getattr(result, "problem", "") or ""),
            str(getattr(result, "server_log", "") or ""), list(getattr(result, "runtime_problems", None) or ()))
    except Exception:  # noqa: BLE001 - no finding, as before
        logger.debug("Could not weigh the suite's own message", exc_info=True)
        return []


def the_suite_s_own_words_when_last_measured(repo_root: str | Path) -> list[str]:
    """`the_suite_failed_in_its_own_words` for the saved measurement, for those who hold no result. Never raises."""
    try:
        saved = last_result(repo_root) or {}
        tests = {str(test.get("name")): test
                 for key in ("criteria", "change_requests") for criterion in (saved.get(key) or {}).values()
                 for test in criterion.get("tests") or []}
        return _the_finding(
            repo_root, [str(test.get("message") or "") for test in tests.values() if test.get("outcome") == "failed"],
            int(saved.get("passed") or 0), str(saved.get("problem") or ""), str(saved.get("server_log") or ""),
            list(saved.get("runtime_problems") or ()))
    except Exception:  # noqa: BLE001 - no finding, as before
        logger.debug("Could not read the saved measurement for the suite's own message", exc_info=True)
        return []


def _longer_names(name: str, names: Sequence[str]) -> list[str]:
    """The other names that hold `name`: a label lookup that is not exact matches those too."""
    return [other for other in names if other != name and name.lower() in other.lower()]


def tests_whose_label_also_matches_a_longer_name(repo_root: str | Path, result: Any) -> list[str]:
    """Failed tests whose label lookup matched two controls because one criterion's name holds another's. Never raises.

    Measured on one run: a test asked for the label "Tag" and the page rightly also had "Filter by tag". A lookup that
    is not exact matches both and refuses, so no right page could pass, and a fixer spent its budget on the page.
    """
    try:
        from app.analysis.interface_checks import controls_the_brief_names

        criteria = json.loads((Path(repo_root) / ".harness" / "acceptance.json").read_text(encoding="utf-8"))["criteria"]
        names = controls_the_brief_names("\n".join(str(c.get("text") or "") for c in criteria))
        problems = []
        for test in getattr(getattr(result, "report", None), "tests", None) or ():
            if test.outcome != "failed":
                continue
            for name in _NOT_EXACT_LABEL.findall(str(test.message or "")):
                longer = _longer_names(name, names)
                if longer:
                    problems.append(
                        f"`{test.name}` asks for the label \"{name}\" without `exact: true`, which also matches "
                        + ", ".join(f'"{other}"' for other in longer)
                        + ", so no product the brief describes can pass it. Find it with `{ exact: true }`. "
                        "This is about the test, not the product."
                    )
        return list(dict.fromkeys(problems))[:6]
    except Exception:  # noqa: BLE001 - no criteria, nothing to say
        return []


#: `assert x == "text"` / `expect(x).toBe('text')`, and `assert len(x) == 10` / `expect(x.length).toBe(10)` /
#: `expect(x).toHaveLength(10)`: a value and its length asserted apart.
_A_VALUE_ASSERTED = (
    re.compile(r"""\bassert\s+(?P<name>[A-Za-z_][\w.]*)\s*==\s*(?P<lit>(?P<q>['"])(?:\\.|(?!(?P=q)).)*(?P=q))"""),
    re.compile(r"""\bexpect\(\s*(?P<name>[A-Za-z_$][\w.$]*)\s*\)\s*\.(?:toBe|toEqual|toStrictEqual)\(\s*"""
               r"""(?P<lit>(?P<q>['"])(?:\\.|(?!(?P=q)).)*(?P=q))\s*\)"""),
)
_A_LENGTH_ASSERTED = (
    re.compile(r"""\bassert\s+len\(\s*(?P<name>[A-Za-z_][\w.]*)\s*\)\s*==\s*(?P<n>\d+)\b"""),
    re.compile(r"""\bexpect\(\s*(?P<name>[A-Za-z_$][\w.$]*)\.length\s*\)\s*\.(?:toBe|toEqual)\(\s*(?P<n>\d+)\s*\)"""),
    re.compile(r"""\bexpect\(\s*(?P<name>[A-Za-z_$][\w.$]*)\s*\)\s*\.toHaveLength\(\s*(?P<n>\d+)\s*\)"""),
)


def _the_literal(text: str) -> str | None:
    import ast

    try:
        value = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return None
    return value if isinstance(value, str) else None


def tests_whose_value_and_length_disagree(repo_root: str | Path) -> list[str]:
    """Each test that asserts a value equals a text and, of the same value, a length that text does not have.

    No value is both, so the test cannot pass whatever is built. Measured on one run: `truncate("Hello, World!", 10)`
    was asserted to equal `"Hello, W..."` (11 characters) and to have length 10; the dispute upheld it, two fixes of a
    right product were reverted for breaking it, and the sprint was planned again.
    """
    findings = []
    try:
        for name, body in sorted(_test_bodies(repo_root).items()):
            lengths: dict[str, set[int]] = {}
            for pattern in _A_LENGTH_ASSERTED:
                for match in pattern.finditer(body):
                    lengths.setdefault(match.group("name"), set()).add(int(match.group("n")))
            if not lengths:
                continue
            for pattern in _A_VALUE_ASSERTED:
                for match in pattern.finditer(body):
                    value = _the_literal(match.group("lit"))
                    said = lengths.get(match.group("name")) or set()
                    if value is None or not said or len(value) in said:
                        continue
                    findings.append(
                        f"`{name}` asserts `{match.group('name')}` equals {match.group('lit')} ({len(value)} characters) "
                        f"and that its length is {min(said)}: no value is both, so it cannot pass whatever is built. "
                        "Work the expected text out again from what the criterion says, so it has the length asserted."
                    )
                    break
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        return []
    return findings


#: A length a test states in its own words: "(exactly 10 chars)", "exactly 10 characters".
_A_LENGTH_STATED = re.compile(r"\bexactly (?P<n>\d{1,4}) (?:chars?|characters?)\b", re.I)
#: The runner's comparison of two texts: pytest's `assert 'got' == 'wanted'`, a JavaScript runner's
#: `Expected: "wanted"` / `Received: "got"`.
_TWO_TEXTS_COMPARED = (
    re.compile(r"""assert (?P<got>'[^'\n]*'|"[^"\n]*") == (?P<wanted>'[^'\n]*'|"[^"\n]*")"""),
    re.compile(r"""Expected:\s*(?P<wanted>"[^"\n]*")\s*\n\s*Received:\s*(?P<got>"[^"\n]*")"""),
)


def tests_whose_expected_text_breaks_their_own_length(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Each failing test that states its result has exactly N characters, got N, and expects a text of another length.

    Measured on one run: `truncate("Hello, world!", 10, suffix=">>")` was expected to equal "Hello, wo>>" (11
    characters) under a docstring saying "exactly 10 chars"; the product returned the 10 the criterion asks for, the
    dispute counted the slice the test's way, and a right product was planned again. Only a measured failure: what
    the product returned has the stated length, and the text the test wants does not.
    """
    if result is None or not getattr(result, "ran", False):
        return []
    try:
        failing = {t.name: str(t.message or "") for t in result.report.tests if t.outcome == "failed"}
        findings = []
        for name, body in sorted(_test_bodies(repo_root).items()):
            stated = {int(m.group("n")) for m in _A_LENGTH_STATED.finditer(body)}
            message = next((m for test, m in failing.items() if test == name or test.endswith(name)), None)
            if len(stated) != 1 or message is None:
                continue
            [n] = stated
            for pattern in _TWO_TEXTS_COMPARED:
                match = pattern.search(message)
                got = _the_literal(match.group("got")) if match else None
                wanted = _the_literal(match.group("wanted")) if match else None
                if got is not None and wanted is not None and len(got) == n and len(wanted) != n:
                    findings.append(
                        f"`{name}` says its result has exactly {n} characters, and the product returned {got!r} "
                        f"({n}), but the test expects {wanted!r} ({len(wanted)}): the expected text breaks the test's "
                        "own length, so it was counted by hand and is wrong. Work it out in the test from the "
                        "criterion (a slice of the input, the suffix added) instead of writing it out."
                    )
                    break
        return findings[:8]
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        return []


#: A failure that is the service refusing a record it already holds: `assert 409 == 201`, `409 Conflict`.
# A 409 the service answered, not any 409 in the message (a line number, a timestamp): measured on one run, a page
# that stores in the browser, with no service, was read as answering 409 and its suite was reopened for it.
_ALREADY_HELD = re.compile(r"assert 409\b|Received:\s*409\b|\b409 Conflict\b|status(?:_code)?\W+409\b|\u2190\s*409\b", re.I)
#: A call that finds something on the page by what a person sees: its argument is a label, not a value a test makes.
_A_LOCATOR_CALL = re.compile(r"(?:getBy\w+|locator|filter|hasText|has_text|get_by_\w+)\s*$")
#: A quoted value handed to a call: `signup(base_url, "alice", "secret")`, `create({ name: 'Docs' })`.
_A_VALUE_IN_A_CALL = re.compile(r"""\(\s*(?:[^()'"]*?,\s*)?(?P<q>['"])(?P<value>[A-Za-z][\w.@-]{1,40})(?P=q)""")
#: The service answered a refusal of what was presented (the credentials did not match) - received, not expected.
_REFUSED_AS_NOT_MATCHING = re.compile(
    r"\bassert 40[13] ==|Received:\s*40[13]\b|\b40[13] (?:UNAUTHORIZED|FORBIDDEN)\b|\bstatus(?:_code)?\W+40[13]\b.{0,20}\bexpected\b",
    re.I)
#: The suite expected an empty collection and got records: `assert [{...}] == []`, `Left contains 4 more items`.
_EXPECTED_NONE_GOT_SOME = re.compile(r"assert \[.+\] == \[\]|Left contains \d+ more items?|assert [1-9]\d* == 0\b")
#: The value a call makes and the quoted value handed with it: `signup(base_url, "alice", "secret123")`.
_A_VALUE_WITH_THE_NEXT = re.compile(
    r"""\(\s*(?:[^()'"]*?,\s*)?(?P<q>['"])(?P<value>[A-Za-z][\w.@-]{1,40})(?P=q)\s*,\s*(?P<r>['"])(?P<next>[^'"\n]{1,60})(?P=r)""")


#: The name a call is made to, just before its opening bracket: `_unique_name(`, `helpers.unique(`.
_THE_CALLEE = re.compile(r"([A-Za-z_$][\w$]*)\s*$")


def _values_made_in(body: str, made_anew: frozenset[str] | set[str] = frozenset()) -> set[str]:
    """The quoted values a test hands to calls, without a locator's argument (`getByLabel('Title')`): a label every
    test of a page finds the same control by is not a record they share. Nor is a value handed to a helper in
    `made_anew` (`helpers_whose_result_differs_each_call`): what reaches the service is a new value on every call."""
    found = set()
    for m in _A_VALUE_IN_A_CALL.finditer(body):
        before = body[max(0, m.start() - 60):m.start()]
        if _A_LOCATOR_CALL.search(before[-30:]):
            continue
        callee = _THE_CALLEE.search(before)
        if callee is not None and callee.group(1) in made_anew:
            continue
        found.add(m.group("value"))
    return found


_HELPER_READINGS = helper_readings_by_suffix()


def _the_helper_s_code(text: str, match: re.Match, body: str) -> str:
    """The code of the helper whose definition `match` found: its indented block, or its braces or arrow expression."""
    if body == "indent":
        indent = len(match.groupdict().get("indent") or "")
        lines = text[match.start():].splitlines()
        kept = lines[:1]
        for line in lines[1:]:
            if line.strip() and len(line) - len(line.lstrip()) <= indent:
                break
            kept.append(line)
        return "\n".join(kept)
    start = match.end()
    if text[start - 1:start] != "{":
        # An arrow's one expression: to the end of its statement.
        rest = text[start:].lstrip()
        if not rest.startswith("{"):
            end = re.search(r";|\n\s*\n|\n(?=\S)", rest)
            return text[match.start():start] + (rest[:end.start()] if end else rest)
        start = text.index("{", start) + 1
    depth = 1
    at = start
    while at < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        at += 1
    return text[match.start():at]


def _its_result_differs_each_call(code: str, made_each_call: Sequence[str], arrow: bool) -> bool:
    """Whether what a helper's `code` returns holds a value made anew on every call, or a name it set from one."""
    def fresh(text: str) -> bool:
        return any(re.search(pattern, text) for pattern in made_each_call)

    named = {m.group(1) for line in code.splitlines() if fresh(line)
             for m in [re.match(r"\s*(?:const\s+|let\s+|var\s+)?([A-Za-z_$][\w$]*)\s*(?::[^=]*)?=(?!=)", line)] if m}
    results = [m.group(1) for m in re.finditer(r"\breturn\b([^\n;]*)", code)]
    if arrow:
        results.append(code.split("=>", 1)[1] if "=>" in code else "")
    return any(fresh(result) or any(re.search(rf"(?<![\w$]){re.escape(name)}(?![\w$])", result) for name in named)
               for result in results)


def helpers_whose_result_differs_each_call(repo_root: str | Path) -> frozenset[str]:
    """The names of the helpers the suite's own files define whose result is a new value on every call - a random id,
    a clock reading, a counter's next value in what they return - by each language's reading; never raises.

    Measured on one run: `_unique_name("Ada")` returned `f"{prefix}-{uuid4().hex[:8]}"`, and "Ada" was read as a name
    six tests shared. A helper defined twice, once making its value anew and once not, is not named.
    """
    made_anew: set[str] = set()
    not_anew: set[str] = set()
    try:
        for path in suite_files(repo_root):
            reading = _HELPER_READINGS.get(path.suffix.lower())
            if reading is None:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for pattern in reading.HELPER_DEFINITIONS:
                for match in re.finditer(pattern, text, re.M):
                    code = _the_helper_s_code(text, match, reading.HELPER_BODY)
                    arrow = reading.HELPER_BODY == "braces" and text[match.end() - 1:match.end()] != "{" and (
                        not text[match.end():].lstrip().startswith("{"))
                    anew = _its_result_differs_each_call(code, reading.VALUES_MADE_EACH_CALL, arrow)
                    (made_anew if anew else not_anew).add(match.group("name"))
    except Exception:  # noqa: BLE001 - no helper is known to make its value anew
        return frozenset()
    return frozenset(made_anew - not_anew)


def _made_differently_elsewhere(name: str, value: str, bodies: dict[str, str]) -> bool:
    """Whether another test makes `value` with another value beside it than test `name` does: then one of them is refused."""
    def pairs(body: str) -> set[str]:
        return {m.group("next") for m in _A_VALUE_WITH_THE_NEXT.finditer(body) if m.group("value") == value}

    own = pairs(bodies.get(name, ""))
    return bool(own) and any(pairs(body) - own for other, body in bodies.items() if other != name)


def tests_that_make_what_other_tests_make(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Each failing test the service answered 409 that makes its record with a value other tests make theirs with.

    The suite runs against one service: the first test to make a record with that value gets it, and every other is
    refused as taken, whatever is built. Measured on one run: 40 calls signed up "alice"; 24 of 48 locked tests failed
    `assert 409 == 201`, and the dispute's rulings on them were refused.
    """
    if result is None or not getattr(result, "ran", False):
        return []
    try:
        # A command or a library has no service: its harness-kept setup runs each test in a directory of its own.
        # Measured on two command-line families: this finding was raised about 19 times on suites whose setup runs
        # each test "in the test's own empty directory" (Fable review 2026-12-10, B5).
        from app.acceptance import start_output

        found = contract.the_pack(repo_root)
        if found is not None and start_output.has_nothing_to_start(found):
            return []
        failing = {t.name: t.message or "" for t in result.report.tests if t.outcome == "failed"}
        if not any(_ALREADY_HELD.search(message) or _REFUSED_AS_NOT_MATCHING.search(message)
                   or _EXPECTED_NONE_GOT_SOME.search(message) for message in failing.values()):
            return []
        bodies = _test_bodies(repo_root)
        # A value handed to a helper that makes a new one from it on every call reaches the service as a value of the
        # test's own (measured on one run: `_unique_name("Ada")`, read as a name six tests shared).
        made_anew = helpers_whose_result_differs_each_call(repo_root)
        made_in = {name: _values_made_in(body, made_anew) for name, body in bodies.items()}
        findings = []
        for name, body in sorted(bodies.items()):
            message = next((m for test, m in failing.items() if test == name or test.endswith(name) or name in test), None)
            if message is None:
                continue
            held = bool(_ALREADY_HELD.search(message))
            refused = bool(_REFUSED_AS_NOT_MATCHING.search(message))
            # Expected nothing and found others' records: measured on one run, three rejection tests signed in as a
            # name 26 tests shared and asserted its list empty, which other tests' records made it on any product.
            emptied = not held and not refused and bool(_EXPECTED_NONE_GOT_SOME.search(message))
            if not (held or refused or emptied):
                continue
            shared = sorted(v for v in made_in.get(name, ()) if sum(v in values for values in made_in.values()) > 1)
            # Refused as not matching only where another test makes the same value with something else beside it
            # (another password): measured on one run, a sign-in test signed up a name 30 tests shared, the sign-up
            # was refused unasserted, and the sign-in with its own password answered 401 - on any product.
            if refused and not held:
                shared = [v for v in shared if _made_differently_elsewhere(name, v, bodies)]
            if not shared:
                continue
            others = sum(shared[0] in values for values in made_in.values()) - 1
            answered = ("the service answered 409" if held else
                        "the service refused what this test presented with it, as another test made it first with "
                        "something else beside it" if refused else
                        "the test expected nothing under it and found the records other tests made under it")
            findings.append(
                f"`{name}` makes its record with '{shared[0]}', which {others} other test(s) make theirs with too, and "
                f"{answered}: the suite runs against one service, so only the first test to make it gets "
                "it, whatever is built. Give each test a value of its own (a name it alone uses, or one made at run "
                "time) and use it throughout that test."
            )
        return findings[:8]
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        return []


def tests_that_cannot_pass(repo_root: str | Path, result: AcceptanceResult) -> list[str]:
    """Locked tests no product can pass, by every check that says so; one list for every caller.

    The review that locks the suite and each test round kept a list each, and
    the round's lacked four of the review's checks. A review that has spent its
    rounds locks the suite with its problems open, so a test only the review
    named - one holding the product to an order no criterion states - was then
    failed against the product and charged to it as a defect no fix could
    close. Checks that make a suite too lenient are not here: a suite that
    passes too much never charges the product for anything, so they stay with
    the review.
    """
    from app.acceptance import (ids_read_without_a_create, spec_dry_run, suite_against_itself, suite_reaches_the_product,
                                the_way_in)

    # These have measured what they say: the spec was run with the product stood in for, or a failure of this run is
    # part of the finding. `findings_that_reopen` leaves them alone.
    # Which check raised each finding, so the review records it under its own name (HR2.Q.1: 36 checks were one
    # bucket in `.harness/check-findings.jsonl`).
    checks: dict[str, str] = {}
    measured = [
        *_by(checks, "spec_dry_run", spec_dry_run.findings(repo_root)),
        *_by(checks, "suite_reaches_the_product", suite_reaches_the_product.findings(repo_root, result)),
        *_by(checks, "the_way_in", the_way_in.findings(repo_root, result)),
        *_by(checks, "tests_that_broke_themselves", tests_that_broke_themselves(repo_root, result)),
        *_by(checks, "tests_that_follow_a_record_by_the_text_they_change",
             tests_that_follow_a_record_by_the_text_they_change(repo_root, result)),
        *_by(checks, "tests_that_match_a_record_by_its_whole_text",
             tests_that_match_a_record_by_its_whole_text(repo_root, result)),
        *_by(checks, "tests_broken_by_their_own_setup", tests_broken_by_their_own_setup(repo_root, result)),
        *_by(checks, "tests_that_need_what_they_never_made", tests_that_need_what_they_never_made(repo_root, result)),
        *_by(checks, "tests_that_assert_a_kept_file_s_text", tests_that_assert_a_kept_file_s_text(repo_root, result)),
        *_by(checks, "tests_that_count_a_list_other_tests_write_to", tests_that_count_a_list_other_tests_write_to(repo_root, result)),
        *_by(checks, "page_tests_that_count_a_shared_list", page_tests_that_count_a_shared_list(repo_root, result)),
        *_by(checks, "python_tests_that_count_a_list_other_tests_write_to", python_tests_that_count_a_list_other_tests_write_to(repo_root, result)),
        *_by(checks, "tests_that_count_every_row_of_a_shared_table", tests_that_count_every_row_of_a_shared_table(repo_root, result)),
        *_by(checks, "the_suite_failed_in_its_own_words", the_suite_failed_in_its_own_words(repo_root, result)),
        *_by(checks, "tests_whose_label_also_matches_a_longer_name", tests_whose_label_also_matches_a_longer_name(repo_root, result)),
        *_by(checks, "tests_that_make_what_other_tests_make", tests_that_make_what_other_tests_make(repo_root, result)),
        *_by(checks, "tests_whose_expected_text_breaks_their_own_length",
             tests_whose_expected_text_breaks_their_own_length(repo_root, result)),
        *_by(checks, "tests_whose_text_found_several_of_their_own_records",
             tests_whose_text_found_several_of_their_own_records(repo_root, result)),
    ]
    # These read a test's text, and text is a guess at what it does.
    read_from_text = [
        *_by(checks, "ids_read_without_a_create", ids_read_without_a_create.findings(repo_root)),
        *_by(checks, "assertions_that_do_not_exist", assertions_that_do_not_exist(repo_root)),
        *_by(checks, "locators_that_do_not_exist", locators_that_do_not_exist(repo_root)),
        *_by(checks, "locators_by_a_name_the_role_never_has", locators_by_a_name_the_role_never_has(repo_root)),
        *_by(checks, "locators_with_invalid_name_option", locators_with_invalid_name_option(repo_root)),
        *_by(checks, "locators_matching_a_pattern_as_text", locators_matching_a_pattern_as_text(repo_root)),
        *_by(checks, "whole_page_lookups_of_a_per_record_control", whole_page_lookups_of_a_per_record_control(repo_root)),
        *_by(checks, "page_assertions_without_await", page_assertions_without_await(repo_root)),
        *_by(checks, "requests_with_a_fetch_body", requests_with_a_fetch_body(repo_root)),
        *_by(checks, "responses_read_without_the_call", responses_read_without_the_call(repo_root)),
        *_by(checks, "contexts_made_from_the_fixture", contexts_made_from_the_fixture(repo_root)),
        *_by(checks, "fetch_calls_written_like_the_fixture", fetch_calls_written_like_the_fixture(repo_root)),
        *_by(checks, "reads_of_what_the_test_does_not_have", reads_of_what_the_test_does_not_have(repo_root)),
        *_by(checks, "tests_that_want_json_from_a_204", tests_that_want_json_from_a_204(repo_root)),
        *_by(checks, "tests_that_filter_for_what_they_never_made", tests_that_filter_for_what_they_never_made(repo_root)),
        *_by(checks, "tests_whose_success_status_the_contract_does_not_give", tests_whose_success_status_the_contract_does_not_give(repo_root)),
        *_by(checks, "tests_that_restart_on_data_they_never_wrote", tests_that_restart_on_data_they_never_wrote(repo_root)),
        *_by(checks, "tests_that_sign_in_as_nobody", tests_that_sign_in_as_nobody(repo_root)),
        *_by(checks, "tests_that_never_open_the_page", tests_that_never_open_the_page(repo_root)),
        *_by(checks, "tests_that_access_storage_before_opening_the_page", tests_that_access_storage_before_opening_the_page(repo_root)),
        *_by(checks, "tests_that_expect_what_they_never_gave", tests_that_expect_what_they_never_gave(repo_root)),
        *_by(checks, "tests_that_assert_an_unstated_order", tests_that_assert_an_unstated_order(repo_root)),
        *_by(checks, "locators_that_contradict_their_assertions", locators_that_contradict_their_assertions(repo_root)),
        *_by(checks, "lists_of_texts_on_one_element", lists_of_texts_on_one_element(repo_root)),
        *_by(checks, "absences_a_longer_text_also_meets", absences_a_longer_text_also_meets(repo_root)),
        *_by(checks, "picks_of_their_own_records_that_miss_one", picks_of_their_own_records_that_miss_one(repo_root)),
        *_by(checks, "filters_that_also_match_another_of_their_own_records",
             filters_that_also_match_another_of_their_own_records(repo_root)),
        # A line the measured page check above already names is named once.
        *_by(checks, "counts_of_every_record_on_a_shared_page",
             _not_named_in(counts_of_every_record_on_a_shared_page(repo_root, result), measured)),
        *_by(checks, "tests_that_wait_for_an_empty_store", tests_that_wait_for_an_empty_store(repo_root, result)),
        # Read from text: once locked, it acts only on a test that fails in a measurement (LF.2068).
        *_by(checks, "tests_that_hold_a_summary_of_a_shared_store_exactly",
             tests_that_hold_a_summary_of_a_shared_store_exactly(repo_root, result)),
        *_by(checks, "tests_with_module_system_mismatch", tests_with_module_system_mismatch(repo_root)),
        *_by(checks, "tests_with_unawaited_async_helpers", tests_with_unawaited_async_helpers(repo_root)),
        *_by(checks, "tests_whose_value_and_length_disagree", tests_whose_value_and_length_disagree(repo_root)),
        *_by(checks, "tests_that_expect_the_ids_they_counted", tests_that_expect_the_ids_they_counted(repo_root, result)),
        # The suite read against itself (LF.2427-LF.2429): two tests making one unique value, both expecting a
        # success; a check that never reads the product; a step on what the test has just shown is not there.
        *_by(checks, "tests_that_create_one_unique_value_twice",
             suite_against_itself.tests_that_create_one_unique_value_twice(repo_root)),
        *_by(checks, "checks_that_never_read_the_product",
             suite_against_itself.checks_that_never_read_the_product(repo_root, result)),
        *_by(checks, "steps_on_what_the_test_showed_absent",
             suite_against_itself.steps_on_what_the_test_showed_absent(repo_root)),
    ]
    return _CannotPass([*measured, *read_from_text], read_from_text, checks)


class _CannotPass(list):
    """The one list every caller reads, knowing which of its findings were only read from a test's text."""

    def __init__(self, found: Sequence[str], read_from_text: Sequence[str], checks: dict | None = None) -> None:
        super().__init__(found)
        self.read_from_text = list(read_from_text)
        #: Each finding's text -> the name of the check that raised it.
        self.checks = dict(checks or {})


#: Where a finding points: its file and line, "`a.spec.js` line 12".
_A_FILE_AND_LINE = re.compile(r"^`([^`]+)` line (\d+)\b")


def _not_named_in(findings: Sequence[str], named: Sequence[str]) -> list[str]:
    """Of `findings`, those whose file and line no finding of `named` points at."""
    taken = {found.groups() for item in named if (found := _A_FILE_AND_LINE.match(str(item)))}
    return [item for item in findings
            if (found := _A_FILE_AND_LINE.match(str(item))) is None or found.groups() not in taken]


def _by(checks: dict, name: str, findings: Sequence[str]) -> list[str]:
    """`findings`, each remembered in `checks` as raised by `name`."""
    found = list(findings or [])
    for text in found:
        checks.setdefault(str(text), name)
    return found


#: A line a finding points at: `line 12`, `line(s) 12, 14`.
_LINES_NAMED = re.compile(r"\bline(?:\(s\))?\s+(\d+(?:,\s*\d+)*)")
#: Where a generated title's fixed part ends: `${...}`.
_A_TITLE_S_VARIABLE = "${"
#: Where a kept note is written; the harness's own folder, read at release.
NOTES_FILE = f"{contract.HARNESS_DIR}/suite-notes.json"
#: How a note opens.
NOT_ACTED_ON = "Read in a locked test's text and not acted on, because the test named does not fail in the last measurement"

#: How the note opens of a finding the suite was reopened for once and that stands after the repair (LF.2479).
REOPENED_ONCE = "Read in a locked test's text and not acted on again, because it stood after the suite was repaired for it"


def _the_tests_at(repo_root: str | Path, finding: str) -> list[str]:
    """The titles of the tests a finding points at, by the file and lines it names, or by its own `name`; [] for none."""
    root = Path(repo_root)
    quoted = re.findall(r"`([^`]+)`", str(finding))
    if not quoted:
        return []
    path = root / quoted[0] if (root / quoted[0]).is_file() else None
    if path is None:
        # A file named from elsewhere than the workspace, or not a file at all: then it is the test's own title.
        files = [item for item in suite_files(repo_root) if item.as_posix().endswith("/" + quoted[0].removeprefix("./"))]
        if not files:
            return [] if re.search(r"\.\w{1,5}$", quoted[0]) else [quoted[0].strip()]
        path = files[0]
    text = path.read_text(encoding="utf-8", errors="replace")
    python = path.suffix.lower() == ".py"
    starts = [(match.start(), suite_parts.said(match.group(1 if python else 2)).strip())
              for match in (_A_PYTHON_TEST if python else _A_TEST_STARTS).finditer(text)]
    lengths = [text.count("\n", 0, at) + 1 for at, _ in starts]
    titles: list[str] = []
    for group in _LINES_NAMED.findall(str(finding)):
        for line in (int(number) for number in group.split(",")):
            before = [index for index, first in enumerate(lengths) if first <= line]
            if before and starts[before[-1]][1] not in titles:
                titles.append(starts[before[-1]][1])
    return titles


def _fails(title: str, failing: Sequence[str]) -> bool:
    fixed = title.split(_A_TITLE_S_VARIABLE, 1)[0].strip()
    return bool(fixed) and any(fixed in name for name in failing)


def findings_that_reopen(repo_root: str | Path, result: Any, found: Sequence[str]) -> list[str]:
    """Of `found`, those that may send a suite already locked back to QA; the others are kept as notes. Never raises.

    Before a first lock, everything goes to QA as it always did: nothing has measured the tests yet. After it, a
    finding read from a test's text reopens the suite only when the test it names fails in the last measurement. A
    locked test that passes on the product is the answer to what its text was suspected of: text patterns raised five
    false findings in two days, each reopening a right suite for 10 to 60 minutes. A finding that names no test, and
    one a check measured, are not judged here and act as before. So does everything when the suite gave no results at
    all (a broken test file can be why); but a product that did not start has measured nothing about any test, and a
    finding waits for a measurement that has.
    """
    try:
        reading = getattr(found, "read_from_text", None)
        if reading is None or not is_locked(repo_root):
            return list(found)
        from app.acceptance.check_findings import has_reopened_the_suite
        report = getattr(result, "report", None)
        tests = list(getattr(report, "tests", None) or ())
        nothing_measured = str(getattr(result, "problem", "") or "").startswith(PRODUCT_DID_NOT_START)
        if not tests and not nothing_measured:
            return list(found)
        # A test that failed only because the product did not start has measured nothing about its own code.
        failing = [] if nothing_measured else [str(t.name) for t in tests if t.outcome == "failed"
                                               and not failed_because_the_product_did_not_start(t.message)]
        kept: list[str] = []
        notes: list[str] = []
        for finding in found:
            if finding in reading and has_reopened_the_suite(repo_root, finding):
                # It was sent, repaired for and locked again once: a test it names that still fails is for a dispute.
                notes.append(f"{REOPENED_ONCE}: {finding}")
                continue
            titles = _the_tests_at(repo_root, finding) if finding in reading else []
            if not titles or any(_fails(title, failing) for title in titles):
                kept.append(finding)
            else:
                notes.append(f"{NOT_ACTED_ON}: {finding}")
        if notes:
            logger.warning("%d finding(s) read in the locked tests' text left as notes: the tests they name do not fail, "
                           "or the suite was reopened for them before", len(notes))
            _keep_notes(repo_root, notes)
        return kept
    except Exception:  # noqa: BLE001 - as before: every finding acts
        logger.debug("Could not weigh the findings against the measurement", exc_info=True)
        return list(found)


#: The checks whose finding settles a dispute: what each reads in a test cannot hold for any product, by the runner's
#: own documented matching, whatever the test asserts. The dispute is told it, and a test it names is never kept as
#: sound. Measured on one run: a dispute called a test right whose absence its own other assertion ruled out; on
#: another, one ruled a test right twice whose pick of its own records missed one it made. A count of every record a
#: page lists, on a service every test shares, holds for no product either; nor does one element found by a text two of
#: the test's own records hold (LF.1614): a dispute named such a test wrong and the repair it asked for kept the locator.
#: Nor an id a file counted for itself on a store other files write to (LF.1710), nor the page's empty state expected
#: on a store other tests write to (LF.1997), nor a summary of that store held to exact values (LF.2068): measured on
#: one run, six such rulings rested on the lead's judgement alone, three went past the cap and shipped deferred.
_SETTLE_A_DISPUTE = (absences_a_longer_text_also_meets, picks_of_their_own_records_that_miss_one,
                     counts_of_every_record_on_a_shared_page, filters_that_also_match_another_of_their_own_records,
                     tests_that_expect_the_ids_they_counted, tests_that_wait_for_an_empty_store,
                     tests_that_hold_a_summary_of_a_shared_store_exactly, lists_of_texts_on_one_element)


#: The characters of the suite's code a dispute is shown.
MOST_CODE_FOR_A_DISPUTE = 16000


def _files_they_import(repo_root: Path, paths: Sequence[str]) -> list[str]:
    """The workspace files `paths` (workspace-relative) import, as the harness's code graph resolves each language's
    imports (`analysis.project_graph`), in the order the graph lists them; [] when it cannot say. Never raises."""
    try:
        from app.analysis.project_graph import build

        graph = build(repo_root)
    except Exception:  # noqa: BLE001 - no graph, no helpers shown first
        return []
    found: list[str] = []
    for path in paths:
        for target in (graph.get(path) or {}).get("imports") or []:
            if target not in found and target not in paths:
                found.append(str(target))
    return found


def the_code_for_a_dispute(repo_root: str | Path, names: Sequence[str], most: int = MOST_CODE_FOR_A_DISPUTE) -> str:
    """The suite's files as a dispute is shown them, those holding a test of `names` first, then the files those
    import, then the rest, cut at `most` characters.

    In the runner's order the cut fell first on the files of the tests being judged (LF.1618): measured on one run, the
    suite's first two files filled the 16,000 characters, the file holding two of the three failing tests was never
    shown, and the judge ruled on code it wrote out from memory - wrongly for all three.

    And the helpers they import come next, never last (LF.2402): measured on a medium run, nine failing tests stopped
    at one line of the suite's shared sign-up helper, the helper's file sorted after the other test files and fell past
    the cut, and the dispute ruled for 505 minutes on tests whose cause it was never shown. A helper outside the
    suite's folder is shown too. What a file imports is read by the code graph, through each language's resolver."""
    root = Path(repo_root)
    files: list[tuple[int, str, str]] = []
    holding: list[Path] = []
    for path in suite_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        python = path.suffix.lower() == ".py"
        titles = [suite_parts.said(match.group(1 if python else 2)).strip()
                  for match in (_A_PYTHON_TEST if python else _A_TEST_STARTS).finditer(text)]
        holds = any(_fails(title, [name]) for title in titles for name in names)
        files.append((0 if holds else 2, path.relative_to(root).as_posix(), text))
        if holds:
            holding.append(path)
    imported = _files_they_import(root, [path.relative_to(root).as_posix() for path in holding]) if holding else []
    ranked = {shown: rank for rank, shown, _ in files}
    for shown in imported:
        if ranked.get(shown) == 0:
            continue
        if shown in ranked:
            files = [(1 if item[1] == shown else item[0], item[1], item[2]) for item in files]
        else:
            try:
                files.append((1, shown, (root / shown).read_text(encoding="utf-8", errors="replace")))
            except OSError:
                continue
    order = {shown: at for at, shown in enumerate(imported)}
    files.sort(key=lambda item: (item[0], order.get(item[1], 0) if item[0] == 1 else 0))
    return "\n\n".join(f"--- {shown} ---\n{text}" for _, shown, text in files)[:most]


def what_the_code_shows_of(repo_root: str | Path, names: Sequence[str]) -> list[tuple[str, str]]:
    """(test name, finding) for each of `names` a check in `_SETTLE_A_DISPUTE` says cannot pass. Never raises."""
    try:
        found = [finding for check in _SETTLE_A_DISPUTE for finding in check(repo_root)]
        return [(name, finding) for finding in found for name in names
                if any(_fails(title, [name]) for title in _the_tests_at(repo_root, finding))]
    except Exception:  # noqa: BLE001 - nothing read, nothing said
        logger.debug("Could not read the suite's code for the dispute", exc_info=True)
        return []


#: A failure the suite's own code raises before it asks the product anything: a call its helper cannot take, or a name
#: it never defines - the traceback's last line is in a file of the suite and the error is of the call or the name.
_A_NAME_THE_SUITE_NEVER_DEFINES = re.compile(r"^E\s+(?:NameError: name '\w+' is not defined|UnboundLocalError)", re.M)
_A_CALL_ITS_CALLEE_CANNOT_TAKE = re.compile(
    r"^E\s+TypeError: (?P<callee>\w+)\(\) (?:takes|missing \d+ required|got an unexpected keyword|got multiple values)",
    re.M)


def _the_suite_defines(repo_root: str | Path | None, name: str) -> bool:
    """Whether a file of the suite (a path with `acceptance` in it) defines the function `name`."""
    if repo_root is None:
        return False
    pattern = re.compile(rf"^\s*(?:async\s+)?def {re.escape(name)}\(", re.M)
    for path in Path(repo_root).rglob("*.py"):
        parts = path.relative_to(repo_root).parts
        if "acceptance" in parts and not {"node_modules", ".venv", "site-packages"} & set(parts):
            try:
                if pattern.search(path.read_text(errors="replace")):
                    return True
            except OSError:
                continue
    return False


def what_the_failure_shows_of(failing: Sequence[tuple[str, str, str]],
                              repo_root: str | Path | None = None) -> list[tuple[str, str]]:
    """(test name, finding) for each failing test, (name, criterion, failure), whose failure is a name its own code
    never defines or a call to a helper of the suite that the helper cannot take: no product can pass it, so it needs no
    judgement and takes no place under the cap. A call to anything the suite does not define - the product's own
    functions, in a library - is the product's to answer, and is never read as the test's fault.

    Measured on one run: a locked test called its account helper with three arguments to a helper that takes two, failed
    with a TypeError in the test's own file through every round and re-plan of two sprints, and the dispute, with the
    cap spent, left it as it was while the fixers rewrote a product that was never asked.

    And a list of texts asserted on a locator that itself says it finds one element, whose one element holds every
    text (`array_on_one_element`): measured on one run, three such tests sent fixers at a right product for over three
    hours and the sprint was planned again. The same failure on a locator that may find a list is the judge's to weigh
    (`what_the_failure_suggests_of`).
    """
    from app.acceptance import array_on_one_element

    found: list[tuple[str, str]] = []
    for name, _criterion, failure in failing:
        text = str(failure or "")
        wrong = array_on_one_element.read(text)
        if wrong is not None and wrong.narrowed_to_one:
            found.append((name, f"its own assertion cannot pass: {wrong.evidence()}"))
            continue
        call = _A_CALL_ITS_CALLEE_CANNOT_TAKE.search(text)
        if _A_NAME_THE_SUITE_NEVER_DEFINES.search(text) or (call and _the_suite_defines(repo_root, call.group("callee"))):
            line = next((ln.strip() for ln in text.splitlines()
                         if re.match(r"E\s+(?:TypeError|NameError|UnboundLocalError)", ln)), "")
            found.append((name, f"the test's own code fails before it asks the product anything ({line[:160]})."))
    return found


def what_the_failure_suggests_of(failing: Sequence[tuple[str, str, str]]) -> list[tuple[str, str]]:
    """(test name, advice) for each failing test, (name, criterion, failure), whose failure is a list of texts asserted
    on one element, on a locator that may find a list: the judge weighs it, nothing is reopened for it alone."""
    from app.acceptance import array_on_one_element

    found: list[tuple[str, str]] = []
    for name, _criterion, failure in failing:
        wrong = array_on_one_element.read(str(failure or ""))
        if wrong is not None and not wrong.narrowed_to_one:
            found.append((name, f"`{name}`: {wrong.evidence()} Unless its locator is meant to find one element for "
                                "each expected entry, the test is wrong, not the product."))
    return found


#: The checks whose finding is advice: what each reads in a test may explain its failure, and a product can still pass
#: it. The QA lead and a dispute are told it; nothing is reopened for it alone.
_ADVICE = (items_found_again_after_an_action, answers_read_without_their_status)


def advice_about_the_suite(repo_root: str | Path) -> list[str]:
    """Every finding of the checks in `_ADVICE`, and where page tests begin differently (LF.2483); never raises."""
    try:
        from app.acceptance.read_before_the_lock import first_steps_that_differ

        return [finding for check in (*_ADVICE, first_steps_that_differ) for finding in check(repo_root)]
    except Exception:  # noqa: BLE001 - advice that cannot be read is not given
        logger.debug("Could not read the suite's code for advice", exc_info=True)
        return []


def what_the_code_suggests_of(repo_root: str | Path, names: Sequence[str]) -> list[tuple[str, str]]:
    """(test name, advice) for each of `names` a check in `_ADVICE` names. Never raises."""
    try:
        found = advice_about_the_suite(repo_root)
        return [(name, finding) for finding in found for name in names
                if any(_fails(title, [name]) for title in _the_tests_at(repo_root, finding))]
    except Exception:  # noqa: BLE001 - nothing read, nothing said
        logger.debug("Could not read the suite's code for the dispute", exc_info=True)
        return []


#: A locked test's failure on a locator that matched nothing.
_MATCHED_NOTHING = re.compile(r"element\(s\) not found|Timeout \d+\s*ms exceeded|waiting for (?:locator|get)", re.I)
#: The text a failed locator was filtered by, as the runner prints it.
_FILTERED_IN_THE_FAILURE = re.compile(r"""hasText:\s*(?:'((?:\\.|[^'\\\n])+)'|"((?:\\.|[^"\\\n])+)")""")


def what_a_text_lost_to_an_action_tells_the_fixer(repo_root: str | Path, failed: Sequence[tuple[str, str]]) -> str:
    """One line for the product's fixer when a failed test, (name, message), matched nothing through a locator filtered
    by a text the test found its item by before acting inside it (see `items_found_again_after_an_action`); "" else.

    Measured on one run: fixers spent about forty minutes on a product whose edit mode swapped the title for a field,
    as its specification said, while the locked test looked for the field inside the item found by that title.
    """
    try:
        found = contract.the_pack(repo_root)
        if found is None or found[0].found_again_after_an_action is None:
            return ""
        advice = items_found_again_after_an_action(repo_root)
        for name, message in failed:
            if not _MATCHED_NOTHING.search(message or ""):
                continue
            filtered = {(m.group(1) or m.group(2)) for m in _FILTERED_IN_THE_FAILURE.finditer(message or "")}
            for finding in advice:
                said = re.search(r'it found by the text "(.*?)" after an action', finding)
                if (said and said.group(1) in filtered
                        and any(_fails(title, [name]) for title in _the_tests_at(repo_root, finding))):
                    return (f"`{name}` finds the item by its text \"{said.group(1)}\" after acting inside it. A product "
                            f"that keeps \"{said.group(1)}\" shown in that item while it is edited (as the field's "
                            "label text, or beside the field) lets the test find it.")
        return ""
    except Exception:  # noqa: BLE001 - a hint that cannot be read is not given
        logger.debug("Could not read the suite's code for the fixer", exc_info=True)
        return ""


def _keep_notes(repo_root: str | Path, notes: Sequence[str]) -> None:
    path = Path(repo_root) / NOTES_FILE
    merged = list(dict.fromkeys([*notes_kept(repo_root), *notes]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged), encoding="utf-8")


def notes_kept(repo_root: str | Path) -> list[str]:
    """The findings `findings_that_reopen` left as notes in this run; never a release gap."""
    try:
        data = json.loads((Path(repo_root) / NOTES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(item) for item in data] if isinstance(data, list) else []


# --- tests that pass before the product exists (LR.23) -------------------------------------------------------------

#: An assertion made only when the product answered well: `if (answer.ok()) { expect(...) }`, `if resp.ok:`,
#: `if response.status_code == 200:`. A test written so passes on a product that answers nothing.
_GUARDED_BY_THE_ANSWER = re.compile(
    r"^\s*(?:if\s*\(\s*!?\s*[\w.$]+\.(?:ok\s*\(\s*\)|ok)\s*\)"
    r"|if\s*\(\s*[\w.$]+\.status\s*(?:\(\s*\))?\s*={2,3}\s*2\d\d\s*\)"
    r"|if\s+[\w.]+\.(?:ok|status_code\s*==\s*2\d\d)\s*:)"
)
#: How many tests may pass on a product that is not built yet before the suite is sent back for them.
PASSING_BEFORE_THE_PRODUCT = 3


def tests_guarded_by_the_answer(repo_root: str | Path) -> list[str]:
    """Each line where a test asserts only when the product answered well, once per file.

    Measured on two larger briefs: 52 of 97 and 84 of 110 locked tests passed on the empty scaffold, most of them
    because their assertions sat inside `if (response.ok()) { ... }`: an answer of 404 skipped every check, and the
    test passed. A test that holds a product to a behaviour fails when the behaviour is missing.
    """
    root = Path(repo_root)
    problems: list[str] = []
    for path in suite_files(repo_root):
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        found = [number for number, line in enumerate(lines, 1) if _GUARDED_BY_THE_ANSWER.match(line)]
        if found:
            where = ", ".join(str(n) for n in found[:12]) + (" and more" if len(found) > 12 else "")
            problems.append(
                f"`{path.relative_to(root) if path.is_relative_to(root) else path}` line(s) {where}: the test asserts "
                "only when the product answered well, so a product that answers nothing (404, no route) passes it. "
                "Assert the answer itself first (its status), then what it holds, with no condition around them."
            )
    return problems


def tests_that_pass_before_the_product(result: AcceptanceResult, nothing_built: bool,
                                       on_an_existing_project: bool = False) -> list[str]:
    """When nothing of the product is built yet: the tests that already pass, if there are enough to mean something.

    The suite is written before the product and its tests are meant to fail now. A test that passes on the scaffold
    holds the product to nothing the scaffold does not already do (measured: more than half of two larger suites).

    On an existing project the tests of what the change leaves as it was pass before it, and must: only a suite that
    passes whole, asking nothing of the change, is named (LF.2615).
    """
    if not nothing_built or not result.ran:
        return []
    passing = [test.name for test in result.report.tests if getattr(test, "outcome", "") == "passed"]
    total = len(result.report.tests)
    if len(passing) < PASSING_BEFORE_THE_PRODUCT or len(passing) * 5 < total:
        return []
    if on_an_existing_project and len(passing) < total:
        return []
    shown = "; ".join(passing[:15]) + (f"; and {len(passing) - 15} more" if len(passing) > 15 else "")
    return [
        f"{len(passing)} of {total} test(s) pass although no sprint has built anything yet: {shown}. A test that "
        "passes before the behaviour exists holds the product to nothing. Read what each one reaches: where the "
        "project's setup already wrote that behaviour and the test asserts what its criterion asks, keep it as it "
        "is. Otherwise make it fail until its criterion is met: check what the criterion asks for, not only that a "
        "page or an answer came back."
    ]


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch("TARGETED_SUITE_REPAIR", BUILT, reader="targeted_repair_switch")
