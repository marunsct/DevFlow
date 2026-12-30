"""Failing-direction conformance for stack packs, with no model and no toolchain (root-cause review 2026-12-12, T4).

`verify_packs.py` proves the passing direction: each pack scaffolds, installs and passes its smoke tests. False alarms
and lost fixes come from the other direction: a test that fails, or code that does not compile, read wrong by the
harness. This checks the contract the harness depends on there, per pack, against outputs captured from real runs
and kept under `tests/` (never written by hand):

- **report**: the pack's unit report, read by `app.acceptance.junit`, names the failing test as failed; the harness's
  locators (`app.analysis.unit_failure_side`, `app.acceptance.first_failing_step`) read the failing test's own file
  and line from its message; and the passed and failed counts are the runner's own totals;
- **totals**: what the runner printed, read by `app.tools.sandbox`, gives the runner's own totals;
- **diagnostics**: a compile error, read by `app.analysis.compiler_check`, is named by file and line, and a warning's
  place is not;
- **pins** (LF.2391): what a product built on the pack ships, as a real run's build and installs resolved it on the
  pack's present pins (`tests/captured/pack-resolutions/<pack>.json`), has no advisory at the release's bar
  (`app.stacks.advisories.BAR`) in OSV - each one found names the fixed release and whether it is a bump of the pack's
  pin within its major line. Measured: the Java pack's pin shipped the embedded server with a critical advisory fixed
  one patch later, and every product on it was "not deliverable" for that alone. The one check that asks the network
  (OSV, through the harness's own `app.tools.osv`); unreachable, it is a gap, never a pass.

A pack whose runner or language has no captured output for a check is listed as a gap: that list is what to capture
next. Runs on the host, in the repository's environment:

    python scripts/loop/pack_conformance.py [pack ...]

Exit 0 when every check that has a fixture holds, 1 otherwise.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


@dataclass(frozen=True)
class Source:
    """Where a captured output is kept: a file under `tests/`, or a module-level string of a test file."""

    path: str
    constant: str = ""


@dataclass(frozen=True)
class ReportCase:
    """A runner's unit report with a failing test, and what the harness must read from it."""

    runner: str
    source: Source
    #: One failing test, by the name the report gives it.
    failing: str
    #: That test's own file (its name) and line, as its failure message gives it; None when the captured report holds
    #: no location (then only the name and the counts are checked).
    at: tuple[str, int] | None
    #: The runner's own totals, as the report states them (`tests`/`failures` attributes, Node's closing comments).
    passed: int
    failed: int


@dataclass(frozen=True)
class TotalsCase:
    """What a runner printed, and the totals it printed."""

    runners: tuple[str, ...]
    source: Source
    passed: int
    failed: int


@dataclass(frozen=True)
class DiagnosticsCase:
    """A compiler's output with an error, and where the error is."""

    language: str
    source: Source
    at: tuple[str, int]
    #: Places the output names for a warning, which must not be read as errors.
    not_at: tuple[tuple[str, int], ...] = ()


CAPTURED = "tests/captured"
COMPILERS = "tests/test_a_compiled_language_is_checked_by_its_compiler.py"

#: Unit reports with failing tests, one per runner that has a captured one.
REPORTS: tuple[ReportCase, ...] = (
    ReportCase("pytest", Source(f"{CAPTURED}/pytest-junit-a-sprint-with-later-sprints-tests-failing-fastapi.xml"),
               "test_signup_success", None, passed=114, failed=23),
    ReportCase("node-test", Source(f"{CAPTURED}/node-24-test-force-exit-cuts-a-file-s-report/acceptance.xml"),
               "[AC-1] npm link in the package directory exposes an hours command runnable from any directory",
               ("hours.test.js", 125), passed=0, failed=20),
    ReportCase("gotestsum", Source(f"{CAPTURED}/gotestsum-junit-failing-http.xml"),
               "TestContentTypeAllHandlers/DeleteNote", ("handlers_test.go", 619), passed=66, failed=2),
    ReportCase("nextest", Source(f"{CAPTURED}/nextest-junit-failing-axum.xml"),
               "test_create_note_id_is_integer", ("handlers.rs", 917), passed=1, failed=27),
    ReportCase("dotnet", Source(f"{CAPTURED}/dotnet-junit-failing-aspnet.xml"),
               "NotesApiTests.LargeRequestBody_Returns400", ("NotesApiTests.cs", 362), passed=3, failed=15),
)

#: Printed output with failing tests, whose totals the runner printed.
TOTALS: tuple[TotalsCase, ...] = (
    TotalsCase(("pytest",), Source(f"{CAPTURED}/pytest-9.2-passed-and-setup-errors.json"), passed=23, failed=9),
    TotalsCase(("pytest",), Source(f"{CAPTURED}/pytest-9.2-failed-passed-and-errors.json"), passed=80, failed=26),
    TotalsCase(("vitest", "pytest"), Source(f"{CAPTURED}/vitest-3.2-then-pytest-9.2-in-one-npm-test.json"),
               passed=43, failed=10),
    TotalsCase(("nextest",), Source(f"{CAPTURED}/cargo-nextest-red-44-tests-15-failed.txt"), passed=29, failed=15),
)

#: Compiler output with an error, as the project's own check command prints it.
DIAGNOSTICS: tuple[DiagnosticsCase, ...] = (
    DiagnosticsCase("go", Source(COMPILERS, "GO"), ("main.go", 6)),
    DiagnosticsCase("rust", Source(COMPILERS, "RUST"), ("main.rs", 3), not_at=(("main.rs", 2),)),
    DiagnosticsCase("java", Source(COMPILERS, "MAVEN"), ("Main.java", 2)),
    DiagnosticsCase("java", Source(f"{CAPTURED}/unit-failure-maven-a-test-file-does-not-compile.txt"),
                    ("NoteServiceTest.java", 122)),
    DiagnosticsCase("csharp", Source(COMPILERS, "DOTNET"), ("Program.cs", 1), not_at=(("Program.cs", 2),)),
    DiagnosticsCase("csharp", Source(f"{CAPTURED}/unit-failure-dotnet-8-a-product-file-does-not-compile.txt"),
                    ("Program.cs", 69), not_at=(("Program.cs", 127),)),
)

#: How a pack's unit command, its `test` script or a file that script runs spells each runner.
RUNNER_SPELLINGS: tuple[tuple[str, str], ...] = (
    ("nextest", r"\bnextest\b"),
    ("gotestsum", r"\bgotestsum\b"),
    ("node-test", r"\bnode\b[^\n]*\s--test\b"),
    ("vitest", r"\bvitest\b"),
    ("jest", r"(?<![\w.-])jest\b"),
    ("ng-test", r"\bng test\b"),
    ("pytest", r"\bpytest\b"),
    ("maven", r"\bmvn\b"),
    ("gradle", r"\bgradle\b"),
    ("dotnet", r"\bdotnet test\b"),
    ("rspec", r"\brspec\b"),
    ("minitest", r"\brails test\b"),
    ("phpunit", r"\bphpunit\b"),
)


def captured(source: Source, root: Path = ROOT) -> Any:
    """The captured output: a module-level string of a test file, a command result (`.json`), or the text."""
    path = root / source.path
    text = path.read_text(encoding="utf-8", errors="replace")
    if source.constant:
        for node in ast.parse(text).body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == source.constant for t in node.targets):
                return ast.literal_eval(node.value)
        raise KeyError(f"{source.path} has no module-level {source.constant}")
    return json.loads(text) if path.suffix == ".json" else text


def locations_read(message: str) -> set[tuple[str, int]]:
    """Every (file name, line) the harness's locators read from a failure's message."""
    from app.acceptance.first_failing_step import where_the_test_was
    from app.analysis.unit_failure_side import _locations

    found: set[tuple[str, int]] = set()
    for pattern in _locations():
        for match in pattern.finditer(str(message or "")):
            line = re.search(r"(\d+)\D*$", match.group(0))
            if line:
                found.add((PurePosixPath(match.group("path").replace("\\", "/")).name, int(line.group(1))))
    where = where_the_test_was(message)
    if where:
        name, _, line = where.rpartition(":")
        found.add((name, int(line)))
    return found


def check_report(text: str, case: ReportCase) -> list[str]:
    """What the harness reads wrong in a failing unit report; [] when it reads it right."""
    from app.acceptance import junit

    report = junit.parse(text)
    if not report.found:
        return [f"{case.runner}: the report was not read as JUnit XML"]
    problems: list[str] = []
    named = [test for test in report.tests if test.name == case.failing]
    if not named:
        problems.append(f"{case.runner}: no test named {case.failing!r} in the report")
    elif named[0].outcome != "failed":
        problems.append(f"{case.runner}: {case.failing!r} read as {named[0].outcome}, not failed")
    elif case.at is not None and case.at not in locations_read(named[0].message):
        problems.append(f"{case.runner}: {case.failing!r} failed at {case.at[0]}:{case.at[1]}, which no locator read "
                        f"(read: {sorted(locations_read(named[0].message)) or 'nothing'})")
    if (report.passed, report.failed) != (case.passed, case.failed):
        problems.append(f"{case.runner}: read {report.passed} passed and {report.failed} failed; the runner said "
                        f"{case.passed} and {case.failed}")
    if report.counted is not None and report.counted != len(report.tests):
        problems.append(f"{case.runner}: the report says it holds {report.counted} tests; {len(report.tests)} were read")
    return problems


def check_totals(result: Any, case: TotalsCase) -> list[str]:
    """What the harness reads wrong in a runner's printed totals; [] when it reads them right."""
    from app.tools.sandbox import _the_counts_a_test_run_reported

    shown = result if isinstance(result, dict) else {"stdout": str(result)}
    read = _the_counts_a_test_run_reported(shown)
    wanted = {"passed": case.passed, "failed": case.failed, "tests": case.passed + case.failed}
    return [] if read == wanted else [f"{'+'.join(case.runners)}: read {read or 'no totals'}; printed {wanted}"]


def check_diagnostics(text: str, case: DiagnosticsCase) -> list[str]:
    """What the harness reads wrong in a compiler's errors; [] when it names the error's file and line, and no
    warning's."""
    from app.analysis.compiler_check import errors_in

    project = Path("/workspace/project")
    named = {(PurePosixPath(f["file"]).name, int(f["line"])) for f in errors_in(text, project, project.parent)}
    problems = []
    if case.at not in named:
        problems.append(f"{case.language}: the error at {case.at[0]}:{case.at[1]} was not named "
                        f"(named: {sorted(named) or 'nothing'})")
    problems += [f"{case.language}: a warning at {name}:{line} was named as an error"
                 for name, line in case.not_at if (name, line) in named]
    return problems


#: What a product built on each pack resolved, captured from a real run with the pack's pins at the time (LF.2391).
RESOLUTIONS = f"{CAPTURED}/pack-resolutions"


def pins_of(pack: Any) -> dict[str, str]:
    """The releases the pack pins, by package: each release family's leading place, read from the pack's own files."""
    pins: dict[str, str] = {}
    for family in getattr(pack, "release_families", ()) or ():
        for package, file, pattern in family.places:
            found = re.search(pattern, str((getattr(pack, "files", None) or {}).get(file) or ""))
            if found:
                pins.setdefault(package, found.group("version"))
    return pins


def check_pins(pack: Any, root: Path = ROOT) -> tuple[list[str], list[tuple[str, str]]]:
    """(problems, gaps) of the pins check: each shipped release of the pack's captured resolution with an advisory at
    the bar, as OSV names it; a gap when there is no capture, it was taken on other pins, or OSV was not reached."""
    from app.stacks.advisories import BAR
    from app.tools import osv
    from app.tools.public_data import NotKnown

    path = root / RESOLUTIONS / f"{pack.name}.json"
    if not path.is_file():
        return [], [("pins", "no resolution")]
    capture = json.loads(path.read_text(encoding="utf-8"))
    if dict(capture.get("pins") or {}) != pins_of(pack):
        return [], [("pins", "captured on other pins")]
    shipped = [osv.Release(str(r["ecosystem"]), str(r["name"]), str(r["version"]))
               for r in capture.get("resolved") or () if not r.get("development")]
    try:
        found = osv.advisories(shipped)
    except NotKnown:
        return [], [("pins", "OSV not reached")]
    problems: list[str] = []
    for release, items in sorted(found.items(), key=lambda kv: (kv[0].ecosystem, kv[0].name)):
        serious = [item for item in items if str(item.severity or "").upper() in BAR]
        if not serious:
            continue
        ids = ", ".join(f"{item.id} ({item.severity.lower()})" for item in serious)
        fixes = [item.fixed for item in serious]
        if not all(fixes):
            how = "no fixed release is named yet for every one: replace it"
        elif all(item.same_major for item in serious):
            how = f"fixed in {max(fixes, key=osv._numbers)}, in the same major line: bump the pack's pin to a release that brings it"  # noqa: SLF001
        else:
            how = f"fixed in {max(fixes, key=osv._numbers)}, a new major line: upgrade the pack's pin with care"  # noqa: SLF001
        problems.append(f"pins: `{release.name}` {release.version} ({release.ecosystem}) ships {ids}; {how}")
    return problems, []


def runners_of(pack: Any) -> tuple[str, ...]:
    """The test runners a pack's unit command runs, read from the command, its `test` script and the files that
    script runs."""
    script = str((getattr(pack, "kept_scripts", None) or {}).get("test") or "")
    texts = [" ".join(getattr(pack, "unit_test", ()) or ()), script]
    texts += [str(body) for path, body in (getattr(pack, "files", None) or {}).items() if path and path in script]
    text = "\n".join(texts)
    return tuple(name for name, spelled in RUNNER_SPELLINGS if re.search(spelled, text))


@dataclass
class PackResult:
    pack: str
    runners: tuple[str, ...]
    language: str
    problems: list[str]
    #: The checks this pack has no captured output for: (check, runner or language).
    gaps: list[tuple[str, str]]


def conformance(pack: Any, root: Path = ROOT) -> PackResult:
    """Every failing-direction check a captured output exists for, on `pack`'s runners and language."""
    runners, language = runners_of(pack), str(getattr(pack, "language", "") or "")
    result = PackResult(pack.name, runners, language, [], [])
    for runner in runners or ("(no runner recognised)",):
        reports = [case for case in REPORTS if case.runner == runner]
        totals = [case for case in TOTALS if runner in case.runners]
        for case in reports:
            result.problems += check_report(captured(case.source, root), case)
        for case in totals:
            result.problems += check_totals(captured(case.source, root), case)
        result.gaps += [(check, runner) for check, cases in (("report", reports), ("totals", totals)) if not cases]
        if reports and all(case.at is None for case in reports):
            result.gaps.append(("location", runner))
    diagnostics = [case for case in DIAGNOSTICS if case.language == language]
    for case in diagnostics:
        result.problems += check_diagnostics(captured(case.source, root), case)
    if not diagnostics:
        result.gaps.append(("diagnostics", language))
    problems, gaps = check_pins(pack, root)
    result.problems += problems
    result.gaps += gaps
    result.problems = list(dict.fromkeys(result.problems))
    return result


def main(names: list[str]) -> int:
    from app.stacks import pack_named
    from app.stacks.packs import ALL_PACKS

    packs = [pack_named(name) for name in names] if names else list(ALL_PACKS)
    results = [conformance(pack) for pack in packs]
    for found in results:
        state = "FAIL" if found.problems else "ok"
        print(f"=== {found.pack} [{found.language}; {', '.join(found.runners) or 'no runner recognised'}]: {state}")
        for problem in found.problems:
            print(f"  - {problem}")
    gaps: dict[tuple[str, str], list[str]] = {}
    for found in results:
        for gap in found.gaps:
            gaps.setdefault(gap, []).append(found.pack)
    print(f"\n{sum(1 for r in results if not r.problems)} of {len(results)} packs hold every check with a fixture.")
    print("No captured output yet (check, runner or language: packs):")
    for (check, subject), packs_without in sorted(gaps.items()):
        print(f"  {check:<11} {subject:<12} {', '.join(packs_without)}")
    return 1 if any(found.problems for found in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
