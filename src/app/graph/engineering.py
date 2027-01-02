"""CI and code review between a batch of work orders and its test rounds, and the
guard that keeps a defect fix from making the product worse.

    specialists -> ci_gate -> code_review -> test_and_triage -> fixes ...

The work orders of a milestone are committed as one batch. CI runs the unit and
acceptance suites and compares them with the state the last sprint was accepted
in: anything that passed then and fails now is a regression, recorded as a
defect. A senior engineer then reads the batch's diff against its work orders;
what blocks becomes a defect with an owner. Both reach the sprint's ordinary
fix loop through the first test round, so nothing new is needed to fix them.

A fix is different: it is one change, made to repair one thing, and a fix that
breaks something else while it is at it is reverted to exactly where it
started. Its defect stays open, with what the attempt broke, so the next try
knows.
"""

from __future__ import annotations

from app.observability.degraded import degraded
from app.tools.version_control import git_safely  # noqa: E402

import json
import logging
import re
from pathlib import Path
from typing import Any, Callable, Sequence

from langchain_core.runnables import RunnableConfig

from app import ci
from app.acceptance import suite
from app.analysis.checker_contradicted import SUSPECTED_FALSE
from app.agents.shared_facts import with_the_facts
from app.agents.specialists import raised_by
from app.sprint import cause as _cause
from app.stacks import contract

logger = logging.getLogger(__name__)

#: How many regressions a CI run turns into defects; one broken build fails
#: every test, and fifty defects for one cause help nobody.
MOST_REGRESSION_DEFECTS = 6


def _root(state: Any) -> str:
    return state["repository"].root_path


def ci_applies(root: str) -> bool:
    """Whether there is anything to measure: a scaffolded project or a locked suite."""
    return contract.read(root) is not None or suite.is_locked(root)


def _tasks(state: Any) -> list[Any]:
    return list(getattr(state.get("milestone_plan"), "delegated_tasks", None) or [])


def _title(task: Any) -> str:
    return str(getattr(task, "title", "") or getattr(task, "task_description", "") or "")[:80]


def owner_of_the_file(state: Any, relative: str) -> str:
    """Who fixes a finding in `relative`: the testing role for a test file, else as `_owner_of` chooses.

    Measured on one run: a unit test naming a function the module does not have was given to the first builder in
    the plan, and two backend fixers in a row left it "still reported".
    """
    try:
        from app.analysis.file_kinds import is_test

        if is_test(str(relative or "")) and any(str(t.specialist_role) == "testing" for t in _tasks(state)):
            return "testing"
    except Exception:  # noqa: BLE001 - chosen as before
        pass
    return _owner_of(state, "")


def _owner_of(state: Any, work_order: str) -> str:
    tasks = _tasks(state)
    for task in tasks:
        if work_order and work_order.strip().lower() in _title(task).lower():
            return str(task.specialist_role)
    for task in tasks:
        if str(task.specialist_role) != "testing":
            return str(task.specialist_role)
    return "backend"


#: What a team's own test that regressed may be instead of a broken product.
#: Not said of the locked acceptance suite, which no fix may change.
#:
#: Measured on one run: sprint 1 wrote unit tests pinning a placeholder filter -
#: "returns all tasks regardless of mode - stub behaviour" - and sprint 4 was the
#: sprint that built filtering. Both tests were reported as regressions,
#: expected to "pass, as they did before"; the one fix tried put the placeholder
#: back, broke four acceptance criteria and was reverted, and the sprint failed
#: on exhausted attempts with 72 of 73 tests passing.
_OR_THE_TEST_IS_OUT_OF_DATE = (
    " Unless what it asserts is behaviour this sprint was meant to change - a "
    "placeholder, or an earlier rule, that this sprint's goal replaces. Then the "
    "test is out of date, not the product: change what it asserts to the behaviour "
    "this sprint delivers, keep the test's name (a test that disappears is counted "
    "as broken), and say in your answer that the test was out of date."
)


#: What a regressed test that no longer exists may be: replaced on purpose.
#:
#: Measured on one run: a batch replaced four unit tests of a placeholder with
#: tests of the behaviour that replaced it. CI reported the four as passing
#: before and failing now; four fix stages looked for a failing test, found
#: none, and one answered "unable to identify failure cause".
_GONE_ON_PURPOSE = (
    " If this sprint replaced what it tested on purpose, a test of the new "
    "behaviour may stand in its place: then nothing is broken - name that test in "
    "your answer and change nothing."
)


def _gone(after: Any, name: str) -> bool:
    """Whether the test `name` ("unit: key") did not run at all in `after`."""
    if after is None:
        return False
    kind, _, key = name.partition(": ")
    ran = after.unit_ran if kind == "unit" else after.acceptance_ran
    now = after.unit if kind == "unit" else after.acceptance
    return bool(ran) and ci._outcome_now(now, key) is None


def regression_defects(state: Any, lost: list[str], after: Any = None) -> list[Any]:
    """A defect for each test that passed before and does not now.

    `after` is the measurement that found them; with it, a test that did not run
    at all is described as gone rather than failing.

    When the product did not build or start for the acceptance suite, its lost
    acceptance tests are not regressions one by one: the test round raises the
    start failure once. Measured live, each was raised as "gone - removed or
    renamed" and queued ahead of that one cause, and a fixer went looking for a
    renamed test in a locked suite.
    """
    from app.agents.specialists import ReportedDefect

    if after is not None and getattr(after, "problem", ""):
        lost = [name for name in lost if not name.startswith("acceptance:")]
    owner = _owner_of(state, "")
    defects = []
    for name in lost[:MOST_REGRESSION_DEFECTS]:
        gone = _gone(after, name)
        unit = name.startswith("unit:")
        defects.append(ReportedDefect(
            description=(
                f"Regression: `{name}` passed before this batch of work orders and "
                + ("is gone now - no test of that name ran." if gone else "fails now.")
            ),
            severity="major",
            reproduction_steps=f"Run the {name.split(':', 1)[0]} tests in the project directory.",
            expected_behavior=(
                ("It still runs and passes." + (_GONE_ON_PURPOSE if unit else ""))
                if gone
                else "It passes, as it did before this sprint's work orders."
                + (_OR_THE_TEST_IS_OUT_OF_DATE if unit else "")
            ),
            actual_behavior=(
                "No test of that name ran after them: it was removed or renamed."
                if gone
                else "It fails after them."
            ),
            affected_files=[],
            owner=owner,
        ))
    if len(lost) > MOST_REGRESSION_DEFECTS:
        defects[-1].actual_behavior += f" ({len(lost) - MOST_REGRESSION_DEFECTS} more tests regressed with it.)"
    return defects


#: How many of the batch's files the language service reads one at a time at
#: the gate - each costs about a second - and how many of its findings become
#: defects. A language read in one project-wide run is not counted
#: (`language_service.underlined_in`).
MOST_FILES_UNDERLINED = 24
MOST_UNDERLINED_DEFECTS = 6  # files


#: How an underlined defect's description ends, so it can be read back.
FAILS_WHEN_IT_RUNS = " - this fails when the code runs."
#: Where a merged defect's own text ends and what other checks said begins
#: (`workflow._one_defect_per_cause`).
SAME_PROBLEM_ELSEWHERE = "\n\nThe same problem, as other checks reported it:\n"
#: A merged finding the language service raised: `- [language service] <file> line N: <message>`, maybe cut short.
#: Either ending: certain, or a finding the product's own run contradicts (LF.1455, `analysis.checker_contradicted`).
_ITS_ENDING = r"(?:" + re.escape(FAILS_WHEN_IT_RUNS) + "|" + re.escape(SUSPECTED_FALSE) + r")"
_A_MERGED_UNDERLINED = re.compile(r"^- \[language service\] (?P<file>\S+) line [\d, ]+: (?P<message>.+?)"
                                  + _ITS_ENDING + r"?$", re.M)
_AN_UNDERLINED_DEFECT = re.compile(r"^(?P<file>\S+) line [\d, ]+: (?P<message>.+?)" + _ITS_ENDING + "$", re.S)


def still_underlined(root: str, description: str) -> bool:
    """Whether the language service certainly still reports what this defect names; False when gone or unknown.

    For a fix's settlement: measured on one gate run, a rewrite of a settings
    module that seven routers imported a missing name from fixed the module's
    own finding, was recorded as fixed unmeasured, and the next round found
    the product still stopped on that name.
    """
    try:
        from app.analysis import dependency_drift
        from app.analysis import compiler_check
        from app.analysis.integration_checks import still_references_what_is_missing
        from app.analysis.language_service import underlined_any
        from app.stacks import type_check
        from app.tools.repository import pinned_project_directory

        unfitting = type_check.still_raised(root, description)
        if unfitting is not None:
            return unfitting
        missing = still_references_what_is_missing(root, description)
        if missing is not None:
            return missing
        pinned = pinned_project_directory(Path(root))
        project = Path(root) / pinned if pinned else None
        left = dependency_drift.still_undeclared(project or Path(root), str(description or ""))
        if left is not None:
            return bool(left)
        own, _, merged = str(description or "").partition(SAME_PROBLEM_ELSEWHERE)
        found = _AN_UNDERLINED_DEFECT.match(own.strip())
        if found is None:
            return False
        target = Path(root) / found.group("file")
        if not target.is_file():
            return False
        # What the defect names: its own message, and each merged finding's (cut at 400 characters, so matched by its
        # start). Measured on two Rust runs: a fixed import stayed "still reported" because any other error in the
        # same file - a borrow error forty lines on - counted as the merged defect's.
        named = [(found.group("file"), found.group("message"))] + [
            (m.group("file"), m.group("message")) for m in _A_MERGED_UNDERLINED.finditer(merged)]

        def holds(file: str, message: str) -> bool:
            message = " ".join(str(message).split())
            return any(file == f and (message == " ".join(said.split()) or message.startswith(" ".join(said.split())))
                       for f, said in named)

        if target.suffix.lower() in compiler_check.SUFFIXES:
            files = list(dict.fromkeys(f for f, _ in named))
            return any(holds(e["file"], e["message"]) for e in compiler_check.findings(root, pinned or "", files))
        for file in dict.fromkeys(f for f, _ in named):
            path = Path(root) / file
            if not path.is_file():
                continue
            now = underlined_any(root, path, path.read_text(encoding="utf-8", errors="replace"), project)
            if now is not None and any(holds(file, f["message"]) for f in now.here):
                return True
        return False
    except Exception:  # noqa: BLE001 - settled as before
        return False


def no_longer_underlined(root: str, description: str) -> str:
    """Why an underlined defect is already fixed, or "" when it still holds or cannot be told.

    The language service is asked again about the file the defect names. One
    run's round queued three defects for one missing export - the round's own,
    and the language service's in the two files that import it - and three for
    one undefined name; each went to a fixer of its own, five to eight minutes
    apiece, after the first had already fixed it. Never raises.
    """
    try:
        from app.analysis import dependency_drift
        from app.analysis.integration_checks import still_references_what_is_missing
        from app.stacks import type_check
        from app.tools.repository import pinned_project_directory

        unfitting = type_check.still_raised(root, description)
        if unfitting is not None:
            return "" if unfitting else "The type check no longer reports what it named."
        missing = still_references_what_is_missing(root, description)
        if missing is not None:
            return "" if missing else "No page references the missing file it named any more, or the file is there."
        pinned = pinned_project_directory(Path(root))
        left = dependency_drift.still_undeclared(Path(root) / pinned if pinned else Path(root), str(description or ""))
        if left is not None:
            # Measured live: a reconciliation fixed since raised `jose` and
            # `starlette`, both declared in effect, and two fixers "declared"
            # them - each change broke the product and was reverted.
            return "" if left else "The harness's manifest reconciliation finds every package it named declared now."
    except Exception:  # noqa: BLE001 - a defect not closed goes to a fixer as before
        pass
    # Its own finding only: measured on one gate run, a defect merged with the
    # findings in its file was read as one message running to the end of what
    # the others said, matched nothing, and was closed as fixed - four of
    # them, while Pyright still reported every one.
    own, merged, _ = str(description or "").partition(SAME_PROBLEM_ELSEWHERE)
    found = _AN_UNDERLINED_DEFECT.match(own.strip())
    if found is None:
        return ""
    try:
        from app.analysis.language_service import underlined_any
        from app.tools.repository import pinned_project_directory

        target = Path(root) / found.group("file")
        if not target.is_file():
            return f"{found.group('file')} no longer exists."
        pinned = pinned_project_directory(Path(root))
        project = Path(root) / pinned if pinned else None
        from app.analysis import compiler_check

        if target.suffix.lower() in compiler_check.SUFFIXES:
            errors = compiler_check.findings(root, pinned or "", [found.group("file")])
            if any(e["file"] == found.group("file") and e["message"] == found.group("message") for e in errors):
                return ""
            if merged and any(e["file"] == found.group("file") for e in errors):
                return ""
            return f"The compiler no longer reports it in {found.group('file')}."
        now = underlined_any(root, target, target.read_text(encoding="utf-8", errors="replace"), project)
        if now is None:
            return ""
        if any(finding["message"] == found.group("message") for finding in now.here):
            return ""
        if merged and now.here:
            # What the others said is shortened in the merge; while the file is
            # still underlined, one of theirs may be what is left.
            return ""
        return f"The language service no longer underlines it in {found.group('file')}."
    except Exception:  # noqa: BLE001 - a defect not closed goes to a fixer as before
        return ""


def underlined_in_the_batch(state: Any, root: str, since: str) -> list[Any]:
    """Defects for what an IDE still underlines in the batch's files, once every work order is done.

    At the write these are notes, because a name may be defined by a file
    another work order has not written yet. At the gate every work order has
    finished, so a name nothing defines is a ReferenceError waiting in the
    product, and an import of a missing export fails as the module loads -
    certain, and named by file and line. See `app.analysis.language_service`.
    """
    from app.agents.specialists import ReportedDefect
    from app.analysis.language_service import (
        ALL_SUFFIXES, service_name, the_missing_name, the_names_the_module_has, underlined_in,
    )

    try:
        from app.tools.repository import pinned_project_directory

        pinned = pinned_project_directory(Path(root))
    except Exception:  # noqa: BLE001
        pinned = None
    project = Path(root) / pinned if pinned else None
    from app.analysis.file_kinds import classify_file, is_scratch

    # A stage's throwaway script is not the product, and the harness removes
    # it: one run's round raised two defects against `tmp_test_run.js` and
    # `tmp_import_from_tests.mjs`, closed only because they were gone by then.
    # The product's own code first, so the cap falls on tests and configuration
    # rather than on whatever sorts last by name.
    files = sorted(
        (p for p in ci.changed_since(root, since)
         if p.lower().endswith(ALL_SUFFIXES) and not is_scratch(p, root)),
        key=lambda p: classify_file(p) != "application",
    )
    findings = underlined_in(root, files, project, MOST_FILES_UNDERLINED)
    missing = _names_their_modules_lack(root, project, findings)
    # The measurement this gate just took: an import the product's own run loaded is the service's word (LF.1455).
    from app.analysis import checker_contradicted

    measured = ci.load(root, "latest")
    defects = []
    for relative in files:
        grouped: dict[str, list[dict]] = {}
        for finding in findings.get(relative) or []:
            grouped.setdefault(finding["message"], []).append(finding)
        for message, where in grouped.items():
            lines = ", ".join(str(f["line"]) for f in where[:6])
            against = checker_contradicted.contradicted(relative, message, measured, root)
            if against:
                checker_contradicted.recorded(root, relative, message, against)
            module, defined, importers = missing.get((relative, message), ("", [], []))
            expected = "Every name the code uses is defined or imported, and every import names something its module exports."
            if "Cannot find module" in message:
                # A path an installed package does not export: say which paths it does (PACKAGE_EXPORTS_NAMED).
                expected += the_names_the_module_has(project or Path(root), Path(root) / relative, where[0])
            if module and not importers:
                from app.analysis.package_exports import exports_said

                # A long list is said to be cut, the names nearest the missing one first (LF.1515).
                expected += (
                    f" `{module}` is a package and exports {exports_said(defined, 20, the_missing_name(message), quote=True)}"
                    " - import one of those names or write the function yourself; a name cannot be added to a package."
                )
            elif module:
                expected += (
                    f" `{module}` defines {', '.join(f'`{n}`' for n in defined[:20]) or 'nothing at its top level'}; "
                    f"{len(importers)} file(s) import this name from it ({', '.join(importers[:6])}): define it in "
                    f"`{module}`, or import a name it defines."
                )
            defects.append(ReportedDefect(
                description=f"{relative} line {lines}: {message}{SUSPECTED_FALSE if against else FAILS_WHEN_IT_RUNS}",
                severity="minor" if against else "major",
                reproduction_steps=f"Read {relative} at line {lines}: `{where[0]['text']}`.",
                expected_behavior=expected,
                actual_behavior=f"{message} ({service_name(relative)}, as an IDE would underline it)"
                + (f". The latest measurement contradicts it: {against}." if against else ""),
                # The module alone when several files import the name from it:
                # one definition there fixes them all, and its importers named
                # as files would join every module they import from into one
                # defect - measured: two modules and nine routers, sixteen
                # findings, one rewrite of four files.
                affected_files=[module] if module and len(importers) > 1 else [relative],
                owner=owner_of_the_file(state, relative),
                kind=_cause.COMPILE_ERROR,
                evidence=[_cause.a_compiler_error(relative, f.get("line"), f.get("code") or "", message) for f in where],
            ))
    defects.extend(_what_the_compiler_says(state, root, since, pinned or ""))
    defects.extend(_files_that_do_not_fit(state, root, ci.changed_since(root, since)))
    # The bundled manifest-drift defect rides after the cap: it is one defect
    # however many imports it names, and truncating it would hide the root
    # cause behind its symptoms (Initiative K.4).
    # Capped by file, not by finding: one file's findings are one fixer's
    # (`workflow._one_defect_per_cause`). Measured on one gate run: a schemas
    # module's twelve unknown imports would have taken every place, and the
    # router that stopped the service was met only a round later.
    kept_files = list(dict.fromkeys(d.affected_files[0] for d in defects if d.affected_files))[:MOST_UNDERLINED_DEFECTS]
    return [
        *[d for d in defects if not d.affected_files or d.affected_files[0] in kept_files],
        *_what_the_manifests_do_not_declare(state, root, since, pinned or ""),
    ]


_UNKNOWN_IMPORT = re.compile(r'"([^"]+)" is unknown import symbol|has no exported member \'([^\']+)\'')


def _names_their_modules_lack(root: str, project: Path | None, findings: dict[str, list[dict]]) -> dict:
    """(file, message) -> (module, names it defines, files importing the name from it), for each unknown import.

    Measured on one gate run: five routers imported `get_settings` from a
    settings module that defined `Settings` and `settings`; each defect named
    an importer, and three rounds of rewrites changed the importers and never
    the module - one definition there.
    """
    from app.analysis.language_service import what_the_module_defines

    base = project or Path(root)
    seen: dict[tuple[str, str], tuple[str, list[str], list[str]]] = {}
    importers: dict[tuple[str, str], list[str]] = {}
    for relative, found in findings.items():
        for finding in found or []:
            name = _UNKNOWN_IMPORT.search(str(finding.get("message") or ""))
            if name is None:
                continue
            answer = what_the_module_defines(base, Path(root) / relative, str(finding.get("text") or ""))
            if answer is None:
                continue
            if not answer[0].is_absolute():
                # A package: nothing in the project defines its names, so there are no importers to bundle.
                seen[(relative, str(finding["message"]))] = (answer[0].as_posix(), answer[1], [])
                continue
            module = answer[0].relative_to(Path(root)).as_posix() if answer[0].is_relative_to(Path(root)) else str(answer[0])
            key = (module, name.group(1) or name.group(2))
            importers.setdefault(key, [])
            if relative not in importers[key]:
                importers[key].append(relative)
            seen[(relative, str(finding["message"]))] = (module, answer[1], importers[key])
    return seen


def _what_the_manifests_do_not_declare(state: Any, root: str, since: str, project: str) -> list[Any]:
    """One bundled defect for the packages the code imports that no manifest declares.

    A bare install can land a package somewhere the product's own commands
    never read, and a clean install then provides none of it: the runner
    fails and the failure looks like a code bug while the manifest is what
    broke. The reconciliation is deterministic - see
    `app.analysis.dependency_drift` - and runs at the gate, once the batch is
    done, because until then another work order may still write the manifest
    entry (Initiative K.4).
    """
    from app.analysis import dependency_drift

    directory = Path(root) / project if project else None
    if directory is None or not directory.is_dir():
        return []
    if not [
        p for p in ci.changed_since(root, since)
        if p.lower().endswith(dependency_drift.CODE_SUFFIXES)
    ]:
        return []
    try:
        found = dependency_drift.undeclared(directory)
    except Exception as error:  # noqa: BLE001 - a check that cannot run finds nothing
        degraded("check.undeclared_dependencies", error)
        return []
    if not found:
        return []
    logger.warning(
        "The CI gate found %d package(s) the code imports that no manifest declares: %s",
        len(found), ", ".join(name for name, _, _ in found[:8]),
    )
    return [dependency_drift.the_bundled_defect(found, owner=_owner_of(state, ""), project=directory)]


def _what_the_compiler_says(state: Any, root: str, since: str, project: str) -> list[Any]:
    """Defects for what the compiler reports, when the batch changed code in a compiled language.

    The language service covers JavaScript, TypeScript and Python file by file;
    for a compiled language the compiler is the language service, asked once
    for the project now that every work order is done. See
    `app.analysis.compiler_check`.
    """
    from app.agents.specialists import ReportedDefect
    from app.analysis import compiler_check

    changed = [p for p in ci.changed_since(root, since) if p.lower().endswith(compiler_check.SUFFIXES)]
    if not changed:
        return []
    try:
        found = compiler_check.findings(root, project, changed)
    except Exception as error:  # noqa: BLE001 - a check that cannot run finds nothing
        degraded("check.compiler_at_ci", error)
        found = []
    defects = []
    for finding in found:
        relative, line, message = finding["file"], finding["line"], finding["message"]
        defects.append(ReportedDefect(
            description=f"{relative} line {line}: {message}{FAILS_WHEN_IT_RUNS}",
            severity="major",
            reproduction_steps=f"Build the project: the compiler stops at {relative} line {line}.",
            expected_behavior="The project compiles: every name is defined or imported and every call matches what it "
                              f"calls.{compiler_check.what_the_package_has(root, project, finding)}",
            actual_behavior=f"{message} (the compiler, as an IDE would underline it)",
            affected_files=[relative],
            owner=_owner_of(state, ""),
            kind=_cause.COMPILE_ERROR,
            evidence=[_cause.a_compiler_error(relative, line, finding.get("code") or "", message)],
        ))
    return defects


def _files_that_do_not_fit(state: Any, root: str, changed: Sequence[str]) -> list[Any]:
    """A defect for each two product files the pack's type check says do not fit together, with both files (M2.43).

    Measured: the fixers of a failing page test were sent the screen alone, four times, while the fault was in what the
    page's shell hands it. Every such pair is raised, one an earlier batch left too, once this one changed some code.
    """
    from app.agents.specialists import ReportedDefect
    from app.stacks import type_check

    defects = []
    for pair in type_check.seams(root) if changed else []:
        first = pair[0]
        declared = type_check.what_it_declares(root, first)
        defects.append(ReportedDefect(
            description=type_check.description(pair),
            severity="major",
            reproduction_steps=f"Run the project's type check and read {first.file} line {first.line} beside {first.other}.",
            expected_behavior="What one file hands the other is what the other takes: the same names, and every one it "
                              "needs. Read both files, then change the side that departs from the specification."
                              + (f" `{first.other}` declares: {declared}" if declared else ""),
            actual_behavior="; ".join(f"{f.file} line {f.line}: {f.message}"
                                      for f in pair[:type_check.MOST_ERRORS_A_DEFECT]),
            affected_files=[first.file, first.other],
            owner=owner_of_the_file(state, first.file),
            kind=_cause.COMPILE_ERROR,
            evidence=[_cause.a_compiler_error(f.file, f.line, str(f.code), f.message) for f in pair],
        ))
    return defects


def ci_gate(state: Any, config: RunnableConfig, ctx: Any) -> dict[str, Any]:
    """Commit the batch, run CI, and record what it broke."""
    from app.graph.workflow import APP_RUN_ID_KEY, _handing_on, _stop_if_cancelled

    _stop_if_cancelled(config["configurable"].get(APP_RUN_ID_KEY))
    root = _root(state)
    if not ci_applies(root):
        return _handing_on(stage="test_and_triage")
    titles = "; ".join(_title(task) for task in _tasks(state)) or "work orders"
    # Before the commit, while the last commit is the batch's start: two work
    # orders that disagree on an interface (plan CM.3's parallel half, off).
    from app.agents import interface_clashes

    clashed = interface_clashes.defects(root, state.get("specialist_outputs") or {}, lambda stage: (
        interface_clashes.role_of(stage) or _owner_of(state, "")))
    batch = ci.commit(root, f"Work orders: {titles}")
    accepted = ci.load(root, "accepted")
    # The last measurement before this batch, as well as the last accepted
    # sprint. Against the accepted state alone, CI was blind for the whole of
    # the first sprint - its baseline is the suite as locked, where nothing
    # passes - and on every re-plan: one run's re-planned batch broke all
    # seven acceptance tests that had passed, the page rendering nothing
    # but its heading, and CI reported no regression.
    before = ci.load(root, "latest")
    after = ci.take(root, "after the work orders")
    lost = list(dict.fromkeys([*ci.regressions(accepted, after), *ci.regressions(before, after)]))
    ci.save(root, after)
    underlined = underlined_in_the_batch(state, root, (before.commit if before else "") or (accepted.commit if accepted else ""))
    if lost:
        logger.warning("CI: %d test(s) regressed since the last accepted sprint or the last measurement", len(lost))
    report = (
        f"Unit tests: {sum(o == 'passed' for o in after.unit.values())} of {len(after.unit)} pass"
        + ("" if after.unit_ran else " (no unit report)")
        + f"; acceptance tests: {sum(o == 'passed' for o in after.acceptance.values())} of "
        f"{len(after.acceptance)} pass."
        + (("\nRegressed - passed when the last sprint was accepted or before this batch, fails now:\n"
            + "\n".join(f"- {n}" for n in lost)) if lost else "")
        + (("\nWhat an IDE underlines in the batch's files, each as its language service states it:\n"
            + "\n".join(f"- {d.description}" for d in underlined)) if underlined else "")
    )
    return _handing_on(
        stage="code_review",
        ci_report=report,
        ci_batch_commit=batch,
        review_defects=[
            *raised_by("regression", regression_defects(state, lost, after)),
            *raised_by("language service", underlined),
            *raised_by("interface clash", clashed),
            *raised_by("schema conformance", schema_differences(state, root)),
        ],
    )


def _sprint_scope_text(state: Any) -> tuple[str, bool]:
    """What the current sprint's plan and work orders say it builds, and whether it is the last sprint."""
    sprints = list(getattr(state.get("sprint_plan"), "sprints", None) or [])
    index = int(state.get("current_sprint_index") or 0)
    sprint = sprints[index] if index < len(sprints) else None
    texts = {c.id: c.text for c in suite.criteria(_root(state))}
    parts = [str(getattr(sprint, "goal", "") or "")] if sprint else []
    for name in ("in_scope", "acceptance_criteria"):
        parts += [str(item) for item in getattr(sprint, name, None) or []]
    parts += [texts.get(cid, "") for cid in getattr(sprint, "criteria", None) or []]
    parts += [f"{_title(task)} {getattr(task, 'task_description', '')}" for task in _tasks(state)]
    return "\n".join(parts), index >= len(sprints) - 1


def schema_differences(state: Any, root: str) -> list[Any]:
    """Defects for the records of the specification's domain model the code does not declare as adopted (PQ.2).

    Measured on the 2026-11-25 product audit: a medium brief's code had integer ids, no created or changed times and
    a plain-text token where its specification adopted UUIDs, times and a hashed token - about twelve fields - and no
    check compared the two. Only the records this sprint's scope names are held to it, every record at the last
    sprint; see `app.analysis.schema_conformance`.
    """
    from app.analysis import schema_conformance

    try:
        from app.tools.repository import pinned_project_directory

        pinned = pinned_project_directory(Path(root))
        project = Path(root) / pinned if pinned else Path(root)
        lines = list(getattr(state.get("technical_specification"), "domain_model", None) or [])
        if not lines:
            document = Path(root) / "docs" / "technical_specification.md"
            lines = schema_conformance.domain_model_lines(
                document.read_text(encoding="utf-8", errors="replace") if document.is_file() else "")
        scope, last = _sprint_scope_text(state)
        owner = "database" if any(str(t.specialist_role) == "database" for t in _tasks(state)) else _owner_of(state, "")
        # Not raised again, and taking no place among those raised: a finding set aside as doubtful after its fix
        # broke a test that passed (LF.1547).
        from app.graph import what_a_revert_broke

        found = schema_conformance.sprint_defects(project, lines, scope, last, owner,
                                                  keep=lambda finding: not what_a_revert_broke.doubtful(root, finding))
    except Exception as error:  # noqa: BLE001 - a check that cannot run finds nothing
        degraded("check.schema_conformance", error)
        return []
    if found:
        logger.warning("The CI gate found %d record(s) the code declares unlike the specification", len(found))
    return found


def _later_sprints(state: Any) -> str:
    """Each later sprint's goal and criteria, for a reviewer of this one."""
    sprints = list(getattr(state.get("sprint_plan"), "sprints", None) or [])
    index = int(state.get("current_sprint_index") or 0)
    texts = {c.id: c.text for c in suite.criteria(_root(state))}
    lines = []
    for number, sprint in enumerate(sprints[index + 1:], index + 2):
        ids = list(getattr(sprint, "criteria", None) or [])
        lines.append(
            f"- Sprint {number}: {getattr(sprint, 'goal', '')}"
            + "".join(f"\n    {cid}: {texts.get(cid, '')}" for cid in ids)
        )
    return "\n".join(lines)


def code_review(state: Any, config: RunnableConfig, ctx: Any) -> dict[str, Any]:
    """A senior engineer reads the batch's diff; what blocks becomes a defect."""
    from app.acceptance.requests import criteria_text
    from app.agents.code_reviewer import build_code_review_request, create_code_reviewer_agent, the_standards
    from app.agents.specialists import ReportedDefect
    from app.graph.acceptance_nodes import criteria_due
    from app.graph.workflow import _handing_on, _run_gated_agent

    root = _root(state)
    from app import delivery

    if delivery.fast() and not delivery.reviews_code_when_fast():
        # Only a finding a test or a check shows ever became a defect here
        # (`what_shows_it`), and the test round runs those tests and checks
        # itself. One run's review took 16 minutes of a frontier model and
        # raised one finding, advice. See `app.delivery`.
        logger.info("Code review left to the tests and checks (fast delivery)")
        return _handing_on(stage="test_and_triage")
    accepted = ci.load(root, "accepted")
    since = accepted.commit if accepted else ""
    diff = ci.diff_since(root, since)
    if not diff.strip():
        return _handing_on(stage="test_and_triage")
    due = set(criteria_due(state) or [])
    criteria = criteria_text([c for c in suite.criteria(root) if not due or c.id in due])
    orders = "\n".join(
        f"- {_title(task)} ({task.specialist_role}): {getattr(task, 'task_description', '')[:400]}"
        for task in _tasks(state)
    )
    later = _later_sprints(state)
    agent = create_code_reviewer_agent(
        model=ctx.judgement_model, checkpointer=ctx.checkpointer,
        repo_root=ctx.repo_root, allow_subdirectories=ctx.allow_subdirectories,
    )
    attempt = int(state.get("sprint_replan_count") or 0), int(state.get("milestone_revision_count") or 0)
    stage_name = f"code_review_{attempt[0]}_{attempt[1]}"
    # The facts the work is built and judged under (plan CM.1).
    # What the specification adopted for records, requests and errors: the data and service bars are held to it (PQ.9).
    standards = the_standards(state.get("technical_specification"))
    request = with_the_facts(build_code_review_request(diff, orders, criteria, str(state.get("ci_report") or ""),
                                                       later, standards=standards), state["repository"].root_path)
    # The changed files held in its memory when today's diff and memory do not show them all; a new file held there
    # is not sent again as a diff of every line (LF.1284).
    from app.agents import review_files

    under = review_files.under_review(root, ci.changed_since(root, since))
    held = review_files.held_for_review(under, root, ctx.judgement_model, stage_name, review_files.opening_of(request))
    if held:
        new = set(ci.new_since(root, since))
        request = with_the_facts(build_code_review_request(
            ci.diff_since(root, since, leaving_out=[path for path in held if path in new]), orders, criteria,
            str(state.get("ci_report") or ""), later, held=held, standards=standards), state["repository"].root_path)
    # The changed files its memory does not hold, as their changed definitions and what uses them (KG.8, off).
    from app.agents import reviews_hold_the_change

    if reviews_hold_the_change.enabled() and under:
        fits = not held and review_files.fits_as_today(under, root, ctx.judgement_model, stage_name,
                                                       review_files.opening_of(request))
        request = reviews_hold_the_change.with_the_change(request, root, [path for path, _ in under], held, fits,
                                                          since)
    # And what the design review approved the specification on, as the builders were told (LF.1512).
    from app.agents.design_review_conditions import with_the_conditions
    from app.graph import findings_on_a_check

    request = with_the_conditions(request, state)
    # Each blocking or major finding asked for the check that shows it (plan item 3, off until measured).
    request = findings_on_a_check.with_checks_asked(request)
    update = _run_gated_agent(
        state, config,
        stage_name=stage_name,
        agent=agent,
        initial_request=request,
        output_key="__code_review__",
        next_stage="code_review",
    )
    if "__code_review__" not in update:
        return update
    review = update.pop("__code_review__")
    update.pop("stage", None)
    from app.graph.acceptance_nodes import criteria_only_later

    later = [
        finding for finding in getattr(review, "findings", None) or []
        if criteria_only_later(state, f"{finding.problem} {finding.fix or ''}")
    ]
    if later:
        logger.info("Code review raised %d finding(s) about criteria later sprints deliver; not defects now", len(later))
    serious = [
        finding for finding in getattr(review, "findings", None) or []
        if finding.severity in {"blocking", "major"} and finding not in later
    ]
    # Only what a test or a check shows becomes a defect; the rest is advice for
    # the milestone review. See `what_shows_it`.
    shown = [(finding, what_shows_it(state, finding)) for finding in serious]
    # One nothing measured is shown by its own check when that fails now; the check goes with its defect (plan item 3).
    shown, carried = findings_on_a_check.code_review_shown(state, shown, stage=stage_name)
    found = [findings_on_a_check.carrying(review_defect(finding, why, _owner_of(state, finding.work_order)),
                                          carried.get(id(finding)))
             for finding, why in shown if why]
    advice = [
        f"{finding.file or finding.work_order}: {' '.join(str(finding.problem).split())}"
        + (f" Suggested: {' '.join(str(finding.fix).split())}" if finding.fix else "")
        for finding, why in shown
        if not why
    ]
    # A finding in the review's own words carries the error its commands printed (FX.8, LF.1412).
    from app.acceptance import errors_as_printed
    from app.graph.workflow import APP_RUN_ID_KEY

    found = errors_as_printed.attached(raised_by("code review", found),
                                       (config.get("configurable") or {}).get(APP_RUN_ID_KEY), stage_name,
                                       source="code review")
    if found:
        logger.info("Code review found %d problem(s) a test or check shows; to fix", len(found))
    if advice:
        logger.info("Code review raised %d finding(s) no test or check shows; advice, not defects", len(advice))
    return _handing_on(
        **update,
        stage="test_and_triage",
        review_defects=[*(state.get("review_defects") or []), *raised_by("code review", found)],
        review_advice=[*(state.get("review_advice") or []), *advice][-MOST_REVIEW_ADVICE:],
    )


#: How much code review advice a sprint keeps for its milestone review.
MOST_REVIEW_ADVICE = 12

#: What a code review finding's actual behaviour says after the measurement that shows it (LF.1462).
REVIEWER_S_READING = ("Only that was measured. The defect above is a reviewer's reading of the code, not measured: "
                      "check it against the code before changing anything, and if it does not hold, say so in "
                      "`blockers` instead of changing the code to match it.")


def review_defect(finding: Any, why: str, owner: str) -> Any:
    """The defect for a code review finding that `why` - a measurement - shows.

    Its actual behaviour is what was measured, not the reviewer's reading of the cause (LF.1462). Measured on one
    medium run: "FastAPI processes middleware in reverse order of registration ... exceptions won't be caught" stood
    under "Actual behavior" of what the brief called a test failure, word for word the description; nothing had
    measured it, and its first fixer spent 21 minutes on it, then a second. The reading stays in the description.
    """
    from app.agents.specialists import ReportedDefect

    return ReportedDefect(
        description=f"Code review ({finding.work_order}): {finding.problem}",
        severity="blocking" if finding.severity == "blocking" else "major",
        reproduction_steps=f"Read {finding.file or 'the files the work order names'}. {why}",
        expected_behavior=finding.fix or "What the work order asked for.",
        actual_behavior=f"{why} {REVIEWER_S_READING}",
        affected_files=[finding.file] if finding.file else [],
        owner=owner,
    )


def what_shows_it(state: Any, finding: Any) -> str:
    """What demonstrates a code review finding, as a sentence; "" when nothing does.

    A reviewer reads a diff and can be wrong. Measured on one run: "the form
    submit handler does not sanitize user input" - on a page that renders with
    `textContent` - became a defect, its fixer escaped the input before
    storing it, and the page then showed "&amp;" where a user typed "&": a
    real bug, made by fixing an unreal one. Another finding said a test
    command's flags were in the wrong order; they were not, and a fix stage
    was spent finding that out.

    Shown means: a criterion due now that the finding names fails in the
    harness's last run of the suite; a test the finding names fails in the
    measurement after this batch; or what an IDE underlines in this batch is
    in the finding's file. Never raises: nothing readable shows nothing.
    """
    text = f"{getattr(finding, 'problem', '')} {getattr(finding, 'fix', '') or ''}"
    try:
        from app.graph.acceptance_nodes import criteria_due, criteria_failing_now

        due = set(criteria_due(state) or [])
        failing = [item for item in criteria_failing_now(state, text) if not due or item in due]
        if failing:
            return f"The acceptance suite shows {', '.join(failing)} failing."
    except Exception:  # noqa: BLE001
        pass
    try:
        latest = ci.load(_root(state), "latest")
        if latest is not None:
            for name, outcome in {**latest.unit, **latest.acceptance}.items():
                bare = ci._bare(name)
                if outcome != "passed" and len(bare) >= 12 and bare in text:
                    return f"`{bare}` fails in the measurement after this batch."
    except Exception:  # noqa: BLE001
        pass
    named = str(getattr(finding, "file", "") or "").strip()
    if named:
        for defect in state.get("review_defects") or []:
            if str(getattr(defect, "source", "")) != "language service":
                continue
            if any(str(f).endswith(named) or named.endswith(str(f)) for f in getattr(defect, "affected_files", None) or []):
                return "An IDE underlines code in this file in this batch."
    return ""


# --- the guard around a fix -----------------------------------------------------------

def before_a_fix(root: str, stage_name: str) -> str:
    """Commit the workspace as the fix will find it; the commit to revert to."""
    if not ci_applies(root):
        return ""
    base = ci.commit(root, f"Before {stage_name}")
    latest = ci.load(root, "latest")
    if latest is None or latest.commit != base:
        # Something changed since the last measurement (a test round edited
        # tests, say), so measure what the fix starts from.
        ci.save(root, ci.take(root, f"before {stage_name}"))
    return base


def _broken_tests(lost: list[str], before: ci.Snapshot | None, after: ci.Snapshot) -> list[str]:
    """Tests in `lost` that genuinely broke, rather than unit tests replaced on purpose.

    Replaced on purpose: every unit test lost is gone - it did not run at all - and none fails that did not fail
    before, with no fewer passing. Unit tests that failed before the fix and still fail do not stop that (LF.1705):
    measured on one run, 23 unit tests failed before a fix (17 in a second copy of the tests, the rest of later
    sprints' routes) that replaced two unit tests of a length limit its defect said to take out with tests of the new
    behaviour, and the two were counted as broken because any unit test failed after it - four reverts of one change.
    """
    if not lost:
        return []
    broken_acceptance = [item for item in lost if item.startswith("acceptance:")]
    if not after.unit_ran:
        return lost
    if any(item.startswith("unit:") and not _gone(after, item) for item in lost):
        return lost
    failed_before = {name for name, outcome in (before.unit if before else {}).items() if outcome != "passed"}
    if any(outcome != "passed" and name not in failed_before for name, outcome in after.unit.items()):
        return lost
    passing_before = sum(1 for outcome in (before.unit.values() if before else ()) if outcome == "passed")
    passing_after = sum(1 for outcome in after.unit.values() if outcome == "passed")
    if passing_after < passing_before:
        return lost
    return broken_acceptance


def _declares_dependencies(relative: str) -> bool:
    """A dependency manifest or its lock file: what a test may need installed, and no behaviour of the product."""
    from app.analysis.manifests import MANIFEST_NAMES

    return Path(relative).name in MANIFEST_NAMES | _LOCK_FILES


_LOCK_FILES = frozenset({"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "Cargo.lock",
                         "go.sum", "composer.lock", "Gemfile.lock"})


#: What a fix's put-back product change broke, by the stage it is charged to, until its attempt is recorded (LF.1447).
PUT_BACK_RECORD = ".harness/put-back.json"


def _read_put_backs(root: str) -> dict[str, Any]:
    try:
        held = json.loads((Path(root) / PUT_BACK_RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def _write_put_backs(root: str, held: dict[str, Any]) -> None:
    path = Path(root) / PUT_BACK_RECORD
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(held, indent=1), encoding="utf-8")


def _note_the_put_back(root: str, stage_name: str, files: Sequence[str], broken: Sequence[str]) -> None:
    """Remember that `stage_name`'s product change to `files` was put back because it broke `broken`. Never raises."""
    try:
        held = _read_put_backs(root)
        held[stage_name] = {"files": [str(f) for f in files][:12], "tests": [str(t) for t in broken][:12]}
        _write_put_backs(root, held)
    except Exception as error:  # noqa: BLE001 - the split stands; only its record is missing
        degraded("record.put_back", error)


def _charge_the_put_back_to_its_fixers(root: str, stage_name: str, fixers: Sequence[tuple[str, Sequence[str]]]) -> None:
    """A batch's put-back charged to each fixer whose files were among those put back. Never raises."""
    try:
        held = _read_put_backs(root)
        entry = held.pop(stage_name, None)
        if not isinstance(entry, dict):
            return
        put_back = {str(path) for path in entry.get("files") or []}
        for name, files in fixers:
            if put_back & {str(path).lstrip("./") for path in files}:
                held[name] = entry
        _write_put_backs(root, held)
    except Exception as error:  # noqa: BLE001
        degraded("record.put_back", error)


def what_was_put_back(root: str, stage: str) -> str:
    """How `stage`'s fix was split, once: its product change put back with the tests it broke named; "" when it was not.

    Before (LF.1447) the split was silent: the function returned "nothing broken", no `reverted` event was recorded,
    and the fixer was settled "its own tests still fail" on the product the harness had just restored. Measured on one
    run: the same rewrite of the page script was made three times in 54 minutes. Never raises.
    """
    try:
        held = _read_put_backs(root)
        entry = held.pop(stage, None)
        if not isinstance(entry, dict):
            return ""
        _write_put_backs(root, held)
        files = ", ".join(f"`{f}`" for f in entry.get("files") or []) or "its product change"
        tests = "; ".join(entry.get("tests") or []) or "tests that passed before it"
        return f"its change to {files} was put back and its tests kept, because it broke {tests}"
    except Exception as error:  # noqa: BLE001 - nothing to add to the attempt
        degraded("record.put_back", error)
        return ""


def _its_tests_without_its_product_change(
    root: str, base: str, before: ci.Snapshot | None, broken: list[str], stage_name: str,
) -> ci.Snapshot | None:
    """The fix's test changes kept, its product changes put back, measured; None when that part breaks too.

    Only when nothing but acceptance tests broke: the acceptance suite runs the
    product, so a change to the project's own unit tests cannot be what broke
    it. Measured live: a fix for "the unit tests fail" rewrote the unit test
    file - 24 tests passed that did not - and changed one router, which broke 13
    sign-in acceptance tests; the whole fix was reverted, the test repair with
    it. The defect's own tests in this measurement then settle it as before.
    """
    from app.analysis.file_kinds import classify_file

    if not broken or not all(item.startswith("acceptance:") for item in broken):
        return None
    try:
        written = ci.commit(root, f"{stage_name} as written, before it is split")
        changed = ci.changed_since(root, base)
        tests = [path for path in changed if classify_file(path) == "test"]
        product = [path for path in changed if path not in tests]
        if not tests or not product:
            return None
        # The dependency declarations stay with the tests first: measured, a fix added a test-only package to the
        # manifest with a test that imports it, the split put the manifest back and kept the test, and the next round
        # spent a sprint attempt on "cannot find package" for a package the fix had declared.
        declared = [path for path in product if _declares_dependencies(path)]
        after = None
        for put_back in ([path for path in product if path not in declared], product) if declared else (product,):
            if not put_back or not ci.restore_paths(root, base, put_back):
                continue
            after = ci.take(root, f"after {stage_name}")
            if not after.problem and not _broken_tests(ci.regressions(before, after), before, after):
                break
            after = None
        if after is None:
            # The fix put back as it was written: whatever judges it next - a net gain kept, a forward repair, the
            # revert - reads the fix that was measured, not its tests alone. Found in building LF.1271: the product
            # changes stayed put back, and a fix kept on its net gain was committed without them.
            if written:
                ci.revert_to(root, written)
            return None
        product = put_back
        logger.warning(
            "Kept %s's change to its tests and put back its change to %s, which broke %d acceptance test(s)",
            stage_name, ", ".join(product), len(broken),
        )
        _note_the_put_back(root, stage_name, product, broken)
        return after
    except Exception:  # noqa: BLE001 - the whole fix is reverted as before
        logger.warning("Could not keep part of %s", stage_name, exc_info=True)
        return None


def _lines_added(root: str, base: str, relative: str) -> set[int] | None:
    """The line numbers `relative` holds now that it did not at `base`; None for every line (a new file)."""
    import subprocess

    try:
        done = subprocess.run([*git_safely(), "-C", root, "diff", "-U0", base, "--", relative],
                              capture_output=True, text=True, errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return set()
    if done.returncode != 0:
        return set()
    if not done.stdout.strip():
        # Not in the diff at all: a file `base` never had and git does not track yet.
        return None
    added: set[int] = set()
    for start, count in re.findall(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", done.stdout, re.M):
        first, many = int(start), int(count) if count else 1
        added.update(range(first, first + many))
    return added


def what_the_fix_made_certain_to_fail(root: str, base: str, measured: Any = None) -> list[str]:
    """What the language service is sure fails when the code runs, on lines the fix wrote; [] when nothing. Never raises.

    A finding about an import that `measured` - the measurement after the fix - contradicts is the service's word and
    reverts nothing (LF.1455): measured, two right fixes were reverted because their regression test imported names
    the service could not resolve from the wrong folder, while the tests importing them passed.
    """
    try:
        from app.analysis import checker_contradicted
        from app.analysis.file_kinds import is_scratch
        from app.analysis.language_service import ALL_SUFFIXES, underlined_in
        from app.tools.repository import pinned_project_directory
        from app.tools.version_control import changed_since

        pinned = pinned_project_directory(Path(root))
        project = Path(root) / pinned if pinned else None
        files = [p for p in changed_since(root, base)
                 if p.lower().endswith(ALL_SUFFIXES) and not is_scratch(p, root)][:MOST_FILES_UNDERLINED]
        if not files:
            return []
        findings = underlined_in(root, files, project, MOST_FILES_UNDERLINED)
        found = []
        for relative in files:
            added = _lines_added(root, base, relative)
            for finding in findings.get(relative) or []:
                if added is None or int(finding.get("line") or 0) in added:
                    against = checker_contradicted.contradicted(relative, str(finding.get("message") or ""), measured,
                                                                root)
                    if against:
                        checker_contradicted.recorded(root, relative, str(finding.get("message") or ""), against)
                        continue
                    found.append(f"`{relative}` line {finding.get('line')}: {finding.get('message')}")
        return found
    except Exception as error:  # noqa: BLE001 - a check that cannot run keeps the fix
        degraded("fix_check.language_service", error)
        return []


def what_the_fix_made_the_compiler_report(root: str, base: str, before_problem: str = "") -> list[str]:
    """The compiler's errors on lines this fix wrote, in a compiled language; [] when none. Never raises.

    The compiled-language half of `what_the_fix_made_certain_to_fail` (A2): the language service reads JavaScript,
    TypeScript and Python only, so a fix in Go, Rust, Java or C# that added a call to nothing, made when nothing passed
    before it, was kept, and every later round failed to build on it. An error the measurement before the fix already
    named (`before_problem`) is not this fix's.
    """
    try:
        from app.analysis import compiler_check
        from app.analysis.file_kinds import is_scratch
        from app.tools.repository import pinned_project_directory
        from app.tools.version_control import changed_since

        files = [p for p in changed_since(root, base)
                 if p.lower().endswith(compiler_check.SUFFIXES) and not is_scratch(p, root)]
        if not files:
            return []
        found = []
        for finding in compiler_check.findings(root, pinned_project_directory(Path(root)) or "", files):
            relative, message = str(finding.get("file") or ""), str(finding.get("message") or "")
            line = int(finding.get("line") or 0)
            if relative not in files or (message and message in str(before_problem or "")):
                continue
            added = _lines_added(root, base, relative)
            if added is None or line in added:
                found.append(f"`{relative}` line {line}: {message}")
        return found
    except Exception as failure:  # noqa: BLE001 - a check that cannot run keeps the fix
        degraded("fix_check.compiler", failure)
        return []


def what_the_fix_did_to_the_install(root: str, base: str) -> str:
    """Why the project's dependencies no longer install, when this fix edited a manifest and the install now fails; "".

    Measured on a small-model run: a fix pinned `python-jose==4.3.0`, which does not exist, and the five fixers after it
    each ended "its own tests still fail" on a project nothing could install, for the rest of the round; the defect that
    carried the registry's answer was raised only when the round ended. A fix that makes the install fail is reverted at
    once, with the installer's words and what the registry has. An install that was already failing is not this fix's.
    """
    try:
        from app.analysis.manifests import MANIFEST_NAMES
        from app.stacks.contract import INSTALL_FAILED, was_installed_at

        notes = [str(line) for line in (suite.last_result(root) or {}).get("repairs") or [] if INSTALL_FAILED in str(line)]
        if not notes:
            return ""
        if was_installed_at(root, base) is False:
            # Measured on a compiled stack whose install builds the code: with the build already failing, every fix that
            # touched the manifest was reverted as "it broke the install", eight in one run, each fixer's work lost.
            return ""
        changed = ci._git(root, "diff", "--name-only", base)
        names = {Path(line.strip()).name for line in (changed.stdout.splitlines() if changed is not None else []) if line.strip()}
        if not names & MANIFEST_NAMES:
            return ""
        return "it broke the install: " + " ".join(notes[-1].split())[:600]
    except Exception as error:  # noqa: BLE001 - a check that cannot run blames nothing
        degraded("fix_check.install", error)
        return ""


#: A manifest's own format, by its name: what reading it as that format must not fail at.
_MANIFEST_FORMATS = (
    (("package.json", "composer.json", "deno.json", "tsconfig.json"), (), "JSON"),
    (("Cargo.toml", "pyproject.toml"), (), "TOML"),
    (("pom.xml",), (".csproj", ".fsproj", ".vbproj", ".props", ".targets"), "XML"),
)


def _the_format_of(name: str) -> str:
    for names, endings, kind in _MANIFEST_FORMATS:
        if name in names or name.endswith(endings or ("\0",)):
            return kind
    return ""


def _unreadable_as(kind: str, text: str) -> str:
    """Why `text` cannot be read as `kind`; "" when it can."""
    try:
        if kind == "JSON":
            import json

            json.loads(text)
        elif kind == "TOML":
            import tomllib

            tomllib.loads(text)
        elif kind == "XML":
            import xml.etree.ElementTree as ElementTree

            ElementTree.fromstring(text)
        return ""
    except Exception as error:  # noqa: BLE001 - what the reader said is the reason
        return str(error).splitlines()[0][:200] or type(error).__name__


def manifests_the_fix_left_unreadable(root: str, base: str) -> str:
    """The manifests this fix left unreadable in their own format, readable at `base`, in one line; "". Never raises.

    Measured on a C# run: a fixer wrote the program's C# into `App.csproj`, nothing had passed before it, so nothing
    "broke", and the fix stood; every later round failed "MSB4025: The project file could not be loaded".
    """
    try:
        changed = ci._git(root, "diff", "--name-only", base)
        found = []
        for line in (changed.stdout.splitlines() if changed is not None else []):
            relative = line.strip()
            kind = _the_format_of(Path(relative).name) if relative else ""
            path = Path(root) / relative
            if not kind or not path.is_file():
                continue
            why = _unreadable_as(kind, path.read_text(encoding="utf-8", errors="replace"))
            if not why:
                continue
            before = ci._git(root, "show", f"{base}:{relative}")
            if before is None or before.returncode != 0 or _unreadable_as(kind, before.stdout):
                continue  # unreadable before this fix too: not this fix's
            found.append(f"`{relative}` ({kind}: {why})")
        return ("it left a manifest unreadable in its own format: " + "; ".join(found)) if found else ""
    except Exception as error:  # noqa: BLE001 - a check that cannot run blames nothing
        degraded("fix_check.manifests", error)
        return ""


def the_start_and_end_of(problem: str, limit: int = 600) -> str:
    """A start or build failure in one line, its opening and its end kept: a traceback names what was raised last.

    Measured on a run whose fixes kept stopping the service: the first 400 characters were the server's own frames,
    so each revert named `add_route` and never the error the framework raised, and the next fixer repeated the change.
    """
    text = " ".join(str(problem or "").split())
    if len(text) <= limit:
        return text
    head = limit // 4
    return text[:head].rstrip() + " ... " + text[-(limit - head - 5):].lstrip()


#: What a revert puts first when the unit tests stopped compiling or starting and no compiler line is the fix's own.
UNIT_TESTS_STOPPED = "the project's unit tests no longer compile or start after it"


def _the_unit_tests_stopped_running(before: ci.Snapshot | None, after: ci.Snapshot) -> bool:
    """Whether the unit tests ran before the fix and did not compile or start after it."""
    was, now = getattr(before, "unit", None) or {}, getattr(after, "unit", None) or {}
    return (bool(getattr(before, "unit_ran", False)) and was.get(ci.UNIT_TESTS_DID_NOT_RUN) != "failed"
            and now.get(ci.UNIT_TESTS_DID_NOT_RUN) == "failed")


def _why_the_unit_tests_stopped(root: str, base: str) -> str:
    """The compiler's errors on lines the fix wrote, else what the unit run said, as the first thing a revert broke."""
    compiled = what_the_fix_made_the_compiler_report(root, base)
    if compiled:
        return "it wrote code the compiler rejects: " + "; ".join(compiled[:3])
    said = " ".join(ci.what_the_unit_run_said(root).split())
    return f"{UNIT_TESTS_STOPPED} ({said[:500]})" if said else UNIT_TESTS_STOPPED


def after_a_fix(
    root: str, base: str, stage_name: str, description: str, contested: str = "",
    on_revert: Callable[[list[str]], Any] | None = None,
    repair_forward: Callable[[str], bool] | None = None,
) -> list[str]:
    """Measure the fix. A fix that broke what passed before it is reverted; returns what it broke.

    `contested`: a passing locked test past judging (`workflow._a_contested_test_past_repair`); a fix whose only
    casualty is that test, and that made others pass, is kept. `on_revert` is called with what the fix broke while
    the fix is still in the workspace, just before it is reverted (`kept_fix_candidates.keep`); its failure reverts nothing differently.
    `repair_forward` is handed, once, what a fix that stopped the product (or whose broken tests all stop at one new
    step) broke, before it is reverted (`judged_fixes.what_a_repair_is_given`); when it changed a file the fix is
    measured and judged again, with no second repair (LF.1271).
    """
    if not base or not ci_applies(root):
        return []
    before = ci.load(root, "latest")
    after = ci.take(root, f"after {stage_name}")
    not_measured = str(getattr(after, "unmeasured", "") or "")
    if not_measured:
        # The harness could not measure the fix (its own memory refusal, a registry it could not resolve), even after
        # waiting once: nothing is judged on that. Measured: a refusal read as "broke 32 tests" reverted a fix. The fix
        # stays and is committed; the last measurement stays the baseline, and the next measurement judges it (A1).
        logger.warning("Kept %s unjudged: the harness could not measure it (%s)", stage_name, not_measured[:200])
        ci.commit(root, f"Fix, not measured: {description[:50]}")
        return []
    # A locked test a dispute ruled wrong is nothing to break (LF.2470). A test seen passing and failing on one product
    # undoes no fix; any other is run again before one is undone (LF.2503).
    from app.graph import broken_tests_run_again, net_gain, ruled_wrong

    lost = ruled_wrong.still_counted(root, ci.regressions(before, after))
    broken = broken_tests_run_again.without_the_unstable(root, _broken_tests(lost, before, after))
    if not net_gain.keeps(broken, after.passing() - (before.passing() if before is not None else set()),
                          product_runs=not after.problem):
        broken = broken_tests_run_again.what_it_broke(root, base, broken, after,
                                                      getattr(before, "product", ""))
    broke_the_install = what_the_fix_did_to_the_install(root, base) or manifests_the_fix_left_unreadable(root, base)
    if broke_the_install:
        broken = [broke_the_install, *broken]
    if broken and after.problem:
        # Every test "broke" because none could run: the cause goes first, or
        # the next fixer reads a list of tests and never the build error.
        # Measured live: one rewrite of the served page broke its build twice,
        # reverted each time as "broke 3 test(s)", the same rewrite again next round.
        cause = the_start_and_end_of(after.problem)
        # Only a product that started before the fix stopped because of it: measured, two fixes were blamed for a start
        # that had already failed, and the next fixer went after a cause they had not made.
        said = ("the product did not start before this fix either" if before is not None and before.problem
                else "the product no longer builds or starts after it")
        broken = [f"{said} ({cause})", *broken]
    elif after.problem.startswith(suite.PRODUCT_DID_NOT_START) and before is not None and not before.problem:
        # Every test still passes the suite's way, and the user's way no longer starts: a regression all the same.
        broken = ["the product no longer starts the way its user starts it after this fix ("
                  + the_start_and_end_of(after.problem) + ")"]
    if broken and not after.problem and _the_unit_tests_stopped_running(before, after):
        # Every unit test "broke" because the unit tests no longer compile or start: the cause goes first, as a build
        # the product's start stops on does above (LF.1620). Measured on a C# run: three test files that did not
        # compile were each reverted as "broke 17 tests", the next fixers were told seventeen names and no error, and
        # two of them wrote the same subclass of a class whose methods cannot be overridden.
        broken = [_why_the_unit_tests_stopped(root, base), *broken]
    if broken:
        # A fix that gains more than it loses on a product that starts is weighed whole below (kept on its net gain,
        # repaired forward, or reverted with the lost tests named), never split silently first (LF.1447): measured, a
        # batch that took a suite from 12 to 19 passing had its product change put back twice for one regression.
        from app.graph import net_gain

        on_its_gain = net_gain.keeps(
            [item for item in broken if item.startswith(("unit: ", "acceptance: "))],
            after.passing() - (before.passing() if before is not None else set()),
            product_runs=not after.problem and not broke_the_install)
        kept = None if on_its_gain else _its_tests_without_its_product_change(root, base, before, broken, stage_name)
        if kept is not None:
            # Committed first, and the measurement saved with that commit (see the end of this function).
            kept.commit = ci.commit(root, f"Fix, its tests only: {description[:50]}") or kept.commit
            ci.save(root, kept)
            return []
    elif not after.passing() - (before.passing() if before is not None else set()):
        # Nothing passed before, so nothing could break, and the fix made
        # nothing pass: a line it wrote that the language service is sure
        # fails is all it changed. Measured on a gate run: with every test red
        # because the service did not start, a fix wrote calls to a function
        # its module never defined, was kept, and the service then crashed at
        # start for every later fixer.
        certain = what_the_fix_made_certain_to_fail(root, base, after)
        if certain:
            broken = ["it wrote code the language service is sure fails when it runs: " + "; ".join(certain[:3])]
        elif after.problem or after.unit.get(ci.UNIT_TESTS_DID_NOT_RUN) == "failed":
            # Asked only of a build that failed: a product that started compiled.
            compiled = what_the_fix_made_the_compiler_report(root, base, before.problem if before is not None else "")
            if compiled:
                broken = ["it wrote code the compiler rejects: " + "; ".join(compiled[:3])]
    gained_now = after.passing() - (before.passing() if before is not None else set())
    from app.graph import net_gain, unit_tests_disagree

    # The locked suite is the definition of done: a fix that made a locked test pass and broke only unit tests stays,
    # and each one is raised naming the locked test it disagrees with (behind its switch).
    product_runs = not after.problem and not broke_the_install
    locked_gained = unit_tests_disagree.locked_tests_gained(broken, before, after, product_runs=product_runs)
    if locked_gained:
        logger.warning("Kept %s: it made the locked %s pass and broke only %d unit test(s), each raised as a defect",
                       stage_name, "; ".join(locked_gained[:3]), len(broken))
        unit_tests_disagree.note(root, broken, locked_gained, [name for name in broken if _gone(after, name)])
        # The tie is kept: the unit tests it broke are not rewritten to agree before the brief is asked (LF.2384).
        from app.graph import locked_test_judged_first

        locked_test_judged_first.link_a_kept_fix(root, stage_name, locked_gained, broken)
        broken = []
    elif broken and unit_tests_disagree.writes_at_once_now_kept(root, broken, after, product_runs=product_runs):
        # Writes made at the same moment, lost before it, are each kept now: losing them outweighs a unit test the
        # workers wrote, which is raised for the next round to bring up to date (LF.1884).
        logger.warning("Kept %s: writes made at the same moment are each kept now, and it broke only %d unit test(s), "
                       "each raised as a defect", stage_name, len(broken))
        unit_tests_disagree.note(root, broken, [unit_tests_disagree.WRITES_AT_ONCE_KEPT],
                                 [name for name in broken if _gone(after, name)])
        broken = []
    elif broken and unit_tests_disagree.a_probe_s_finding_now_answered(root, broken, after, description,
                                                                       product_runs=product_runs):
        # The harness's probe that raised this defect, asked again, no longer finds it: a unit test pinning the answer
        # the fix replaced is raised for the next round to bring up to date, never a reason to put the finding back.
        logger.warning("Kept %s: the probe that raised it no longer finds it, and it broke only %d unit test(s), each "
                       "raised as a defect", stage_name, len(broken))
        unit_tests_disagree.note(root, broken, [unit_tests_disagree.PROBE_FINDING_ANSWERED],
                                 [name for name in broken if _gone(after, name)])
        broken = []
    # Weighed against the tests that genuinely broke, not every test that no longer passes: `lost` counts the unit
    # tests a fix replaced on purpose, which `_broken_tests` forgives. Found in a code review: a fix that broke one
    # criterion and renamed four unit tests on purpose (every unit test passing after it) was weighed as five broken,
    # and had to make 15 tests pass to stay instead of 4. What is not a test's name (the install, the build) is not
    # weighed. The renamed tests' new names are not a gain either, or a fix that only renamed them would buy its
    # broken criterion back with them.
    broken_tests = [item for item in broken if item.startswith(("unit: ", "acceptance: "))]
    weighed_gain = gained_now
    if any(item.startswith("unit: ") and item not in broken for item in lost):
        known_before = {f"unit: {name}" for name in (before.unit if before is not None else {})}
        weighed_gain = {item for item in gained_now if not item.startswith("unit: ") or item in known_before}
    if broken and net_gain.keeps(broken_tests, weighed_gain, product_runs=product_runs):
        logger.warning(
            "Kept %s: it made %d test(s) pass and broke %d unit test(s), which the next round raises: %s",
            stage_name, len(weighed_gain), len(broken_tests), "; ".join(broken_tests[:3]),
        )
        # The locked tests it made pass are tied to the unit tests it broke, for the judge (LF.2384).
        from app.graph import locked_test_judged_first

        locked_test_judged_first.link_a_kept_fix(
            root, stage_name, sorted(item for item in weighed_gain if str(item).startswith("acceptance: ")), broken)
        broken = []
    if broken and contested and broken == [contested] and gained_now and not after.problem:
        # The test the suite could not be repaired for, broken alone by a fix that makes others pass: measured on one
        # run, eight such fixes of a DELETE criterion were reverted for a test asserting JSON on a 204.
        logger.warning("Kept %s: it made %d test(s) pass and broke only the contested %s", stage_name,
                       len(gained_now), contested)
        broken = []
    if broken and repair_forward is not None:
        # Repaired forward before it is reverted (LF.1271): measured on a medium run, two correct fixes were reverted
        # because each exposed the next fault behind it, and the correct part went with the fault.
        from app.graph import judged_fixes

        handed = judged_fixes.what_a_repair_is_given(root, before, after, broken)
        if handed and repair_forward(handed):
            logger.warning("Repaired %s forward, which broke %d thing(s); measuring it again", stage_name, len(broken))
            return after_a_fix(root, base, stage_name, description, contested=contested, on_revert=on_revert)
    if broken:
        # A change that made failing unit tests pass and failed a locked test: the two are tied, for the judge (LF.2383).
        from app.graph import locked_test_judged_first

        locked_test_judged_first.link_a_revert(root, stage_name, broken, gained_now)
    if broken and on_revert is not None:
        try:
            on_revert(broken)
        except Exception as swallowed:  # noqa: BLE001 - the fix is reverted as before
            degraded("fix_check.before_revert", swallowed)
    if broken and ci.revert_to(root, base):
        if after.problem and any(str(item).startswith("the product no longer builds or starts") for item in broken):
            from app.agents import start_breaks

            start_breaks.record(root, stage_name, the_start_and_end_of(after.problem))
        # What the reverted fix had gained as well, so whether a whole fix
        # should go for one broken test can be measured: the snapshot after a
        # reverted fix is not kept. Measured live: a fix that rewrote the served
        # page was reverted for one broken test, with no record of what it fixed.
        gained = after.passing() - (before.passing() if before is not None else set())
        logger.warning(
            "Reverted %s: it broke %d test(s) that passed before it, and had made %d pass that did not",
            stage_name, len(broken), len(gained),
        )
        return broken
    if broken:
        # The revert failed (git refused, timed out or found a lock) and was tried once more. Found in a code review:
        # the fix that broke tests then fell through to here, was committed as "Fix: ..." and its measurement saved
        # as the new baseline, so the next regression check no longer saw what it broke. It is reported as broken,
        # neither committed nor saved, and the next measurement compares against the last good one.
        if ci.revert_to(root, base):
            logger.warning("Reverted %s on the second try: it broke %d test(s)", stage_name, len(broken))
        else:
            logger.error("Could not revert %s, which broke %d test(s): left uncommitted", stage_name, len(broken))
        return broken
    no_test_reached = ci.reached_no_test_and_said_no_cause(before, after)
    if no_test_reached:
        # Judged on what did run (`ci.regressions` leaves the suite out), and not kept as the baseline: the next fix
        # would be measured against a suite of no tests, and nothing it broke there would be seen.
        logger.warning("Kept %s with its acceptance suite unjudged: %s", stage_name, no_test_reached)
        ci.commit(root, f"Fix, not measured: {description[:50]}")
        return []
    # Committed first, and the measurement saved with the commit it measured. Found in a code review: the snapshot
    # was saved with the commit before the fix's own, so the next fix's `before_a_fix` read "the workspace moved
    # since it was measured" and ran the unit tests and the acceptance suite again on the product just measured.
    after.commit = ci.commit(root, f"Fix: {description[:60]}") or after.commit
    ci.save(root, after)
    # The start-break streak is ended at settlement, by a kept fix that changed the product and was measured
    # (`workflow._settle_the_fix`): kept here, a fix that changed nothing ended it.
    return []


#: Measurements spent finding which fixer of a broken batch broke it, at most.
MOST_ATTRIBUTION_MEASUREMENTS = 3


def after_a_batch(
    root: str, base: str, stage_name: str, description: str, fixers: Sequence[tuple[str, Sequence[str]]],
    contested: str = "",
) -> tuple[list[str], list[str]]:
    """Measure a batch of fixes made side by side; (what it broke, the fixers whose changes were put back).

    `fixers` are (fixer, the files it wrote), newest writer first. A batch that broke what passed before it has each
    fixer's files put back in turn, newest first, and is measured again each time: the first whose putting back leaves
    nothing broken is the culprit, and only its change is reverted. Measured (deep review 2026-11-18, A3): 8 of 37
    recent reverts were a whole batch put back for one fixer's change. With nothing to tell the fixers apart, or no
    single fixer to blame, the whole batch is reverted as before.

    Only a fixer that wrote is a suspect (LF.1543, `batch_attribution`): one that wrote nothing no longer sends the
    whole batch back, and a batch whose every changed file one fixer wrote is that fixer's, with no measurement.
    """
    from app.graph import batch_attribution

    every = [name for name, _ in fixers]
    kept: dict[str, str] = {}

    def keep_the_batch(_broken: list[str]) -> None:
        kept["commit"] = ci.commit(root, f"{stage_name} as written, before it is measured fixer by fixer")

    broke = after_a_fix(root, base, stage_name, description, contested=contested,
                        on_revert=keep_the_batch if len(fixers) > 1 else None)
    whole = kept.get("commit", "")
    if not broke:
        # A split's put-back is each fixer's whose files it put back, recorded with its attempt (LF.1447).
        _charge_the_put_back_to_its_fixers(root, stage_name, fixers)
        return [], []
    suspects = batch_attribution.writers(fixers)
    cleared = [name for name in every if name not in {suspect for suspect, _ in suspects}]
    if not whole or not suspects:
        batch_attribution.note(stage_name, batch_attribution.NOT_TOLD_APART, len(fixers), every, broke)
        return broke, every
    only = batch_attribution.the_only_writer(fixers, batch_attribution.changed_between(root, base, whole) or [])
    if only and ci.revert_to(root, base):
        # The batch without `only`'s files is the workspace at `base`, measured before the batch: nothing to measure.
        logger.warning("Put back %s, the one fixer of %s that changed the product; its change broke %d test(s)",
                       only, stage_name, len(broke))
        batch_attribution.note(stage_name, batch_attribution.ONLY_WRITER, len(fixers), [only], broke, cleared)
        return broke, [only]
    for name, files in suspects[:MOST_ATTRIBUTION_MEASUREMENTS]:
        if not ci.revert_to(root, whole) or not ci.restore_paths(root, base, [str(path) for path in files]):
            break
        if not after_a_fix(root, base, stage_name, description, contested=contested):
            logger.warning("Kept %d fix(es) of %s and put back %s, whose change broke %d test(s)",
                           len(fixers) - 1, stage_name, name, len(broke))
            batch_attribution.note(stage_name, batch_attribution.ONE_CULPRIT, len(fixers), [name], broke, cleared)
            return broke, [name]
    ci.revert_to(root, base)
    batch_attribution.note(stage_name, batch_attribution.NO_ONE_CULPRIT, len(fixers), every, broke)
    return broke, every


def accepted_state(root: str) -> list[str]:
    """Measure the workspace as the sprint is accepted, the next sprint's baseline; the unit tests it holds open."""
    if not ci_applies(root):
        return []
    try:
        measured = ci.take(root, "accepted")
        ci.save(root, measured, accepted=True)
    except Exception as error:  # noqa: BLE001 - a missing baseline only means fewer regressions found
        degraded("measure.accepted_state", error)
        return []
    return sorted(name for name, outcome in measured.unit.items() if outcome != "passed")


def suite_locked(root: str) -> None:
    """The first baseline: the scaffold and the locked suite, before any feature."""
    if not ci_applies(root):
        return
    try:
        commit_id = ci.commit(root, "Acceptance suite locked")
        from app.acceptance import regression_contract

        if regression_contract.applies(root):
            # A seeded product's own green tests are the first baseline, held
            # by the CI gate from here (plan BW.1).
            measured = ci.take(root, "the seeded product, as the suite was locked")
            logger.info("Regression contract: %d test(s) of the seeded product pass and are held",
                        len(measured.passing()))
            ci.save(root, measured, accepted=True)
            regression_contract.record_the_baseline(measured)
            return
        ci.save(root, ci.Snapshot(label="suite locked", commit=commit_id), accepted=True)
    except Exception as error:  # noqa: BLE001
        degraded("measure.first_baseline", error)
