"""A unit test that keeps failing beside a green locked suite is set aside, not handed to fixers (behind `UNIT_TEST_QUARANTINE`).

Deep review 2026-11-18, item B6: the model that writes the product writes its unit tests after the code, so they
mirror it; when one disagrees with the locked acceptance suite, fixers chase it, are reverted for breaking it, and
the product ships with it failing ("own unit tests still fail and ship failing" in 28 of the last 150 runs). The locked
suite is the definition of done; and a failing unit test of the product's own lost a hidden or quality test no more
often than any run (`completion_verdict`, B4).

A unit test that fails in `TIMES` measurements of different product states, each beside a locked suite that passed
in full, is set aside: it is no longer raised as a defect, nor holds the release, and the record (`STORE`) names it,
why, and where its file went. Its file is moved to `FOLDER` when every test of that file failed; a file holding a
test that passes stays where it is, so no passing test leaves the run. Nothing is deleted. The release names each
set aside as a note.

A unit run that did not compile names no test and no file in its report, so it is raised as before while the run can
still fix it. At release, when that run would ship anyway (`set_aside_what_does_not_compile`, OR.16): measured on a
service run, two test files that did not compile shipped as "the project's unit tests did not compile or start", with
no file named, and kept every other unit test from running for the customer too. There the compiler is asked which
files fail; when it names only unit test files, each is moved to `FOLDER`, the unit tests run again, and the release
names each file, where it went and the compiler's first error. When the compiler names a file of the product, or the
tests still do not compile once those files are aside, every file goes back and the release says what it said before.

A runner whose report names a test by its class, not its file (Maven's Surefire, a .NET or a Python class name such as
`app.notes.NoteControllerTest`), had its tests set aside by name and its file left where it was: measured on a
service run, 26 tests of one class were set aside, the class stayed in the test folder, and the CI file the product
shipped ran it and failed. The file is now found from the name too: the one unit test file whose path ends with the
dotted name, or else whose name is the class's (`_Finder`); two that answer to it, or none, and nothing is moved.

At release (`set_aside_failing_at_release`): the CI file's unit test step is the one a stranger runs, and its run is
one more measurement of the product. When it fails beside a locked suite that passed in full, every unit test failing
in it is set aside at once and the step runs again; a file whose every test failed is moved, and a failing test in a
file that also holds tests that pass is marked skipped in that file's source (`unit_test_skip_marks`, LF.1991: Java's
JUnit, Python's pytest and unittest, JavaScript's `it`/`test`), recorded in `MARKED`. Only when the step then passes
is that kept; otherwise every file goes back, byte for byte, and the release says what it said before. A test no row
of the table can mark, or that its file does not name exactly once, sets nothing aside.

Not done: keeping only tests that kill a deliberate change the suite misses needs mutation data per unit test, which
no run records.

A switch: it changes what blocks a run.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: The record of each failing unit test's measurements and of each set aside.
STORE = ".harness/quarantined_unit_tests.json"
#: Where a file whose every test failed is moved: the harness's own folder, so no runner collects it.
FOLDER = ".harness/quarantined-unit-tests"
#: Measurements of different product states a test must fail in, each beside a green locked suite.
TIMES = 2
#: How the release's note begins; the audit's switch-firing check reads it.
SET_ASIDE = "unit test(s) were set aside, not raised as defects:"
WHY = f"it failed in {TIMES} measurements of the product while the locked acceptance suite passed in full"
#: The kind of a file set aside at release because it did not compile, and how the release's note of them begins.
DID_NOT_COMPILE = "did not compile"
FILES_SET_ASIDE = ("unit test file(s) did not compile and were set aside at release, so the project's other unit "
                   "tests could run:")
#: How many times the compiler is asked again, when setting aside the files it named lets it reach others.
MOST_COMPILE_ROUNDS = 3
#: The kind of a test set aside at release because it failed in the CI file's own unit test step there.
AT_RELEASE = "failed at release"
WHY_AT_RELEASE = ("the project's own unit tests failed when the CI file's unit test step ran at release while the "
                  "locked acceptance suite passed in full; their files were moved out of the test folder, so the CI "
                  "file runs the rest")
#: The kind of a test set aside at release by marking it skipped in its own file, whose other tests pass (LF.1991).
MARKED_AT_RELEASE = "marked skipped at release"
WHY_MARKED_AT_RELEASE = ("the project's own unit tests failed when the CI file's unit test step ran at release while "
                         "the locked acceptance suite passed in full; each was marked skipped in its own file, whose "
                         "other tests pass, so the CI file runs the rest")
#: Each test marked skipped at release: its file, its key and the marker written, so a later measurement counts it as
#: set aside and anyone can take the marker out again.
MARKED = f"{FOLDER}/marked-skipped.json"
#: Characters of a set-aside test's first failure line the release shows.
MOST_FIRST_LINE = 200
#: Where the release keeps that the CI file's unit step failed again on data its own first run wrote (LF.2022).
LEFT_BEHIND = f"{FOLDER}/left-by-a-run.json"
#: How the release's note of it begins; a note, not a gap that blocks (`completion_verdict`).
LEAVES_DATA = "The project's unit tests leave data behind:"
#: A nested class's name after its outer class's (`Outer$Inner`, `Outer+Inner`) and a parametrized test's arguments:
#: neither is part of its file's name.
_NOT_THE_FILE_S = re.compile(r"[$+\[(].*$")
_NAME_PARTS = re.compile(r"[./\\:]+")
#: A class name a runner gives every test (Node's reporter: `test`): it names no one file.
_NAMES_NO_FILE = frozenset({"test", "tests", "spec", "specs"})


def enabled() -> bool:
    return is_on("UNIT_TEST_QUARANTINE", ON_BY_DEFAULT)


def _read(root: Path) -> dict[str, Any]:
    try:
        found = json.loads((root / STORE).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(root: Path, record: dict[str, Any]) -> None:
    (root / STORE).parent.mkdir(parents=True, exist_ok=True)
    (root / STORE).write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def set_aside(repo_root: str | Path) -> dict[str, dict[str, str]]:
    """Each unit test set aside so far: name -> {why, file, moved_to}; {} when none or off."""
    if not enabled():
        return {}
    return dict(_read(Path(repo_root)).get("set_aside") or {})


def the_file_a_name_points_to(names: str, files: list[str]) -> str | None:
    """Which of `files` (the project's unit test files) a report's "where" names when it names a class, not a file:
    the one whose path, less its extension, ends with the dotted name (`app.notes.NoteTest` ->
    `.../app/notes/NoteTest.java`, `tests.test_notes.TestNotes` -> `tests/test_notes.py`), else the one named as the
    class is; None when none or two answer to it."""
    from app import ci

    stems = {path: PurePosixPath(path).with_suffix("").as_posix() for path in files}
    for part in reversed([p for p in str(names or "").split(ci.WHERE.strip()) if p.strip()]):
        segments = [s for s in _NAME_PARTS.split(_NOT_THE_FILE_S.sub("", part.strip())) if s]
        for end in range(len(segments), 0, -1):
            if segments[end - 1].lower() in _NAMES_NO_FILE:
                continue
            tail = "/".join(segments[:end])
            found = [path for path, stem in stems.items() if stem == tail or stem.endswith("/" + tail)]
            if not found:
                found = [path for path, stem in stems.items() if PurePosixPath(stem).name == segments[end - 1]]
            if len(found) == 1:
                return found[0]
            if found:
                return None  # two files answer to the name: neither is the one
    return None


class _Finder:
    """The test file each unit outcome's key names, inside the repository, found once per place a key names."""

    def __init__(self, root: Path, project: str) -> None:
        self.root, self.project = root, project
        self._found: dict[str, Path | None] = {}
        self._files: list[str] | None = None
        self._texts: dict[str, str] | None = None

    def file_of(self, key: str) -> Path | None:
        from app import ci

        if ci.WHERE not in key:
            return None
        where, test = (part.strip() for part in key.rsplit(ci.WHERE, 1))
        if where not in self._found:
            self._found[where] = self._look(where)
        return self._found[where] or self._holding(test)

    def named_by_the_report(self, key: str) -> bool:
        """Whether the report says which file the test is in; False where only the test's own name told it."""
        from app import ci

        self.file_of(key)
        return self._found.get(key.rsplit(ci.WHERE, 1)[0].strip()) is not None

    def _unit_test_files(self) -> list[str]:
        if self._files is None:
            from app.stacks import unit_test_home

            self._files = unit_test_home.unit_test_files(self.root)
        return self._files

    def _holding(self, test: str) -> Path | None:
        """The one unit test file that writes the test's own name before a parenthesis, for a report that names a
        package, an assembly or a display name where others name a file (LF.2618); None when none or several do."""
        name = re.split(r"[/(\[]", test, maxsplit=1)[0].strip()
        name = re.split(r"\.|::", name)[-1].strip()
        if not re.fullmatch(r"\w{4,}", name):
            return None
        if self._texts is None:
            self._texts = {}
            for path in self._unit_test_files():
                try:
                    self._texts[path] = (self.root / path).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
        written = re.compile(rf"(?<!\w){re.escape(name)}\s*\(")
        holding = [path for path, text in self._texts.items() if written.search(text)]
        return (self.root / holding[0]).resolve() if len(holding) == 1 else None

    def _look(self, where: str) -> Path | None:
        from app import ci

        # Where a test lives may be its file twice over, as the suite around it and as its class (Vitest's report:
        # `tests/ui.test.js › tests/ui.test.js`): each part is tried as a path, the nearest the test first (LF.2014).
        parts = [where, *reversed([p.strip() for p in where.split(ci.WHERE.strip()) if p.strip()])]
        for part in dict.fromkeys(parts):
            for base in (self.root / self.project, self.root):
                candidate = (base / _from_the_workspace(part, self.root)).resolve()
                # A name with no extension is no test file: a package's name is its compiled program's too (LF.2618).
                if candidate.suffix and candidate.is_file() and candidate.is_relative_to(self.root.resolve()):
                    return candidate
        # A class, not a file: the runner's report names no file (LF.1954).
        named = the_file_a_name_points_to(where, self._unit_test_files())
        return (self.root / named).resolve() if named else None


def _from_the_workspace(where: str, root: Path | None = None) -> str:
    """`where` from the workspace's root when a report names it by the sandbox's mount (`/workspace/<project>/...`,
    as Node's JUnit reporter writes a test's file), else as given. Measured on a web run: the release looked for the
    sandbox's path inside the worker, found no file, and set nothing aside. A path that leaves the mount is kept as
    given, so it still names no file of the workspace.

    A report written where the workspace is its own folder names each file by the workspace's absolute path, and the
    key it is recorded under has that path's per-run values replaced (`ci.stable`: a workspace named after its run
    becomes `workspace-run-~`), so no such path is on disk. Measured on a service run: two failing unit tests beside a
    green locked suite were set aside by no rule, neither in the run nor at release, and the CI file shipped red. A
    path that is the workspace's own, once both are made stable the same way, is taken from the workspace's root."""
    from app.agents.workspace_paths import THE_SANDBOX_S_MOUNT

    path = PurePosixPath(where)
    if ".." in path.parts:
        return where
    mount = PurePosixPath(THE_SANDBOX_S_MOUNT)
    if path.is_relative_to(mount) and path != mount:
        return path.relative_to(mount).as_posix()
    if root is not None and path.is_absolute():
        from app import ci

        named = PurePosixPath(ci.stable(where))
        for base in dict.fromkeys((Path(root).resolve().as_posix(), Path(root).as_posix())):
            stable_base = PurePosixPath(ci.stable(base))
            if len(named.parts) == len(path.parts) and named.is_relative_to(stable_base) and named != stable_base:
                return PurePosixPath(*path.parts[len(stable_base.parts):]).as_posix()
    return where


def finder(root: str | Path, project: str) -> Callable[[str], Path | None]:
    """The test file each unit outcome's key names, inside the repository (None when none on disk), found once per
    place a key names: for a caller that reads many keys of one report."""
    return _Finder(Path(root), project).file_of


def _the_file(root: Path, project: str, key: str) -> Path | None:
    """The test file a unit outcome's key names, inside the repository; None when the key names none on disk."""
    return _Finder(root, project).file_of(key)


def after_a_green_measurement(repo_root: str | Path, outcomes: dict[str, str], fingerprint: str,
                              project: str = "", messages: dict[str, str] | None = None) -> list[str] | None:
    """Count this measurement's failing unit tests, set aside each failing for the `TIMES`-th time, and return the
    failing tests still to be raised; None when off or nothing could be read. Never raises.

    `outcomes` is each unit test's outcome in this measurement, which the locked suite passed in full beside;
    `fingerprint` names the product state measured, so one state measured twice counts once; `messages` is what each
    failing test said, by the same key.

    A test that shows writes made at the same moment failing or lost (`concurrent_write_probe.
    shows_writes_at_once_failing`) is never set aside, nor moved with its file: the locked suite sends its writes one
    at a time, so its passing says nothing about them. Measured on one run: two unit tests that sent 16 creates at
    once were set aside because the locked suite passed, and the product shipped losing writes made at once.
    """
    if not enabled() or not outcomes or not fingerprint:
        return None
    try:
        from app.acceptance.concurrent_write_probe import shows_writes_at_once_failing

        root = Path(repo_root)
        record = _read(root)
        seen: dict[str, list[str]] = {k: list(v) for k, v in (record.get("seen") or {}).items()}
        aside: dict[str, dict[str, str]] = dict(record.get("set_aside") or {})
        failing = sorted(key for key, outcome in outcomes.items() if outcome == "failed")
        held = {key for key in failing if shows_writes_at_once_failing(key, (messages or {}).get(key, ""))}
        from app.graph import unit_test_against_the_brief

        held |= set(unit_test_against_the_brief.supported(root, failing, messages))
        still: list[str] = []
        finder = _Finder(root, project)
        for key in failing:
            if key in held:
                aside.pop(key, None)
                still.append(key)
                continue
            if key in aside:
                continue
            states = seen.setdefault(key, [])
            if fingerprint not in states:
                states.append(fingerprint)
            if len(states) < TIMES:
                still.append(key)
                continue
            entry = {"why": WHY, "file": "", "moved_to": ""}
            path = finder.file_of(key)
            if path is not None and path.is_file():
                entry["file"] = str(path.relative_to(root.resolve()))
                # Every test the file holds, by whichever name the report gives it (a nested class's tests too).
                same_file = {k: o for k, o in outcomes.items() if finder.file_of(k) == path}
                # Moved only where the report names the file: one of a package may hold what its other tests call, and
                # no run follows here to show it. At release one does (`set_aside_failing_at_release`).
                if same_file and finder.named_by_the_report(key) and all(o == "failed" for o in same_file.values()) \
                        and not held & set(same_file):
                    target = root / FOLDER / entry["file"]
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(path), str(target))
                    entry["moved_to"] = str(target.relative_to(root))
                    # The file's other tests go with it: each failed too.
                    for other in same_file:
                        aside.setdefault(other, {**entry})
            aside[key] = entry
            logger.warning("Set aside the unit test %s: %s", key, WHY)
        still = [key for key in still if key not in aside]
        _write(root, {"seen": seen, "set_aside": aside})
        return still
    except Exception as error:  # noqa: BLE001 - raised as before
        degraded("unit_quarantine.count", error)
        return None


def raised_beside_a_green_suite(repo_root: str | Path) -> bool:
    """Whether a round's failing unit run, beside a locked suite that passed in full, is still raised as a defect.

    True unless every failing test in the runner's report is now set aside; True when off or nothing could be read.
    """
    if not enabled():
        return True
    try:
        from app import ci
        from app.acceptance.unstable import fingerprint
        from app.stacks import contract

        read = ci.unit_outcomes_in_the_pack_s_report(repo_root)
        if read is None or not read[1] or not any(outcome == "failed" for outcome in read[0].values()):
            return True  # no test named failing: the run itself failed, and is raised as before
        project = str((contract.read(repo_root) or {}).get("project") or "")
        still = after_a_green_measurement(repo_root, read[0], fingerprint(repo_root), project,
                                          ci.unit_failure_messages_in_the_pack_s_report(repo_root))
        return still is None or bool(still)
    except Exception:  # noqa: BLE001 - raised as before
        logger.debug("Could not read the unit run beside a green suite", exc_info=True)
        return True


def without_those_set_aside(repo_root: str | Path, failing: list[str]) -> list[str]:
    """`failing` less the unit tests set aside, compared by name as the release names them."""
    aside = set_aside(repo_root)
    if not aside:
        return list(failing)
    from app import ci

    names = {*aside, *(ci.stable(k) for k in aside)}
    return [name for name in failing if name not in names and ci.stable(name) not in names]


def _compile_errors(root: Path, project: str) -> list[dict]:
    """The compiler's errors for the project, each with its file from the workspace; [] when it cannot say."""
    from app.analysis import compiler_check

    return compiler_check.findings(root, project)


def set_aside_what_does_not_compile(repo_root: str | Path, unit_failures: Callable[[], list[str]],
                                    compile_errors: Callable[[], list[dict]] | None = None) -> list[str] | None:
    """Set aside the unit test files that do not compile, and return the unit tests failing once they are aside; None
    when nothing was set aside and the run is as it was. Never raises.

    For a release about to ship a unit run that did not compile (`ci.UNIT_TESTS_DID_NOT_RUN`). `unit_failures` runs
    the unit tests again; `compile_errors` asks the compiler (the project's compile check by default). Only when every
    file the compiler names is one of the project's own unit test files is any moved, and only when the unit tests then
    run and write their report is that kept: otherwise each file goes back where it was.
    """
    if not enabled():
        return None
    root = Path(repo_root)
    moved: dict[str, dict[str, str]] = {}
    try:
        from app import ci
        from app.stacks import contract, unit_test_home

        project = str((contract.read(root) or {}).get("project") or "")
        ask = compile_errors or (lambda: _compile_errors(root, project))
        now: list[str] | None = None
        for _ in range(MOST_COMPILE_ROUNDS):
            errors = [e for e in ask() if str(e.get("file") or "") not in moved]
            files = list(dict.fromkeys(str(e.get("file") or "") for e in errors))
            if not files or not all(f and (root / f).is_file() and unit_test_home.is_a_unit_test_file(root, f)
                                    for f in files):
                now = None
                break
            for name in files:
                first = next(e for e in errors if str(e.get("file") or "") == name)
                target = root / FOLDER / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(root / name), str(target))
                moved[name] = {"why": f"it did not compile: line {first.get('line')}: {str(first.get('message'))[:200]}",
                               "file": name, "moved_to": str(target.relative_to(root)), "kind": DID_NOT_COMPILE}
            now = list(unit_failures())
            if not any(name in ci.UNIT_RUNS_WITHOUT_A_REPORT for name in now):
                break
            now = None
        if now is None:
            _put_back(root, moved)
            return None
        record = _read(root)
        record["set_aside"] = {**(record.get("set_aside") or {}), **moved}
        _write(root, {"seen": record.get("seen") or {}, "set_aside": record["set_aside"]})
        logger.warning("Set aside %d unit test file(s) that did not compile: %s", len(moved), ", ".join(moved))
        return now
    except Exception as error:  # noqa: BLE001 - the release says what it said before
        degraded("unit_quarantine.did_not_compile", error)
        _put_back(root, moved)
        return None


def _put_back(root: Path, moved: dict[str, dict[str, str]]) -> None:
    for name, entry in moved.items():
        try:
            if (root / entry["moved_to"]).is_file():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(root / entry["moved_to"]), str(root / name))
        except OSError:
            logger.warning("Could not put back the unit test file %s", name)


#: The line of pytest's report body that says what failed (`E       sqlite3.OperationalError: ...`); the body begins
#: with the test's own source (`self = <...>`), which says nothing of it.
_PYTEST_S_ERROR = re.compile(r"^E\s+(\S.*)$")


def first_line(message: str) -> str:
    from app.tools.untrusted_text import defanged

    lines = [line.strip() for line in str(message or "").splitlines() if line.strip()]
    line = next((m.group(1) for line in lines if (m := _PYTEST_S_ERROR.match(line))), lines[0] if lines else "")
    return defanged(line, MOST_FIRST_LINE).strip()


def record_the_data_left_behind(repo_root: str | Path, folders: list[str], failed: dict[str, str]) -> None:
    """Keep, for the release's note, that the CI file's unit step failed on data its own first run wrote (`folders`,
    removed before it ran again and passed) and what failed on it (`failed`: each test's message). Never raises."""
    try:
        target = Path(repo_root) / LEFT_BEHIND
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({"folders": list(folders), "failed": {k: first_line(v) for k, v in failed.items()}},
                                     indent=1) + "\n", encoding="utf-8")
    except OSError:
        logger.warning("Could not record the data the unit tests left behind")


def _the_data_left_behind_note(root: Path) -> list[str]:
    try:
        found = json.loads((root / LEFT_BEHIND).read_text(encoding="utf-8"))
        folders, failed = list(found.get("folders") or []), dict(found.get("failed") or {})
    except (OSError, ValueError, AttributeError, TypeError):
        return []
    if not folders:
        return []
    each = "; ".join(f"{name}: {first}" if first else name for name, first in list(failed.items())[:4])
    more = f"; and {len(failed) - 4} more" if len(failed) > 4 else ""
    return [(f"{LEAVES_DATA} when the CI file's unit step ran again at release, {len(failed)} test(s) failed on what "
             f"its first run wrote to {', '.join(f'`{f}`' for f in folders)} (the product's own data, not a folder "
             f"of the tests' own): {each}{more}. Without it the step passed; a person who runs the unit tests twice "
             f"meets those failures.")[:1200]]


def set_aside_failing_at_release(repo_root: str | Path, outcomes: dict[str, str], messages: dict[str, str] | None,
                                 run_again: Callable[[], bool], project: str = "") -> list[str] | None:
    """Set aside every unit test failing in the CI file's unit test step at release, beside a locked suite that passed
    in full, and return their names when the step then passes; None when nothing was set aside. Never raises.

    `outcomes` is each unit test's outcome in that step's run, `messages` what each failing test said; `run_again`
    runs the step once more and says whether it passed. Each failing test must be named in a unit test file of the
    project: a file holding no test that did not fail is moved, which leaves it out of the step and of every later
    run; in a file that also holds a test that did not fail, each failing test is marked skipped in the file's source
    (`unit_test_skip_marks`). A test that shows writes made at once failing is never set aside
    (`after_a_green_measurement`). When any is not, or the step still fails once they are aside, every file goes back
    where it was, byte for byte, and the record is unchanged.
    """
    if not enabled():
        return None
    root = Path(repo_root)
    moved: dict[str, dict[str, str]] = {}
    originals: dict[str, bytes] = {}
    try:
        from app import ci
        from app.acceptance.concurrent_write_probe import shows_writes_at_once_failing
        from app.stacks import unit_test_home

        said = messages or {}
        failing = sorted(key for key, outcome in outcomes.items() if outcome == "failed")
        if not failing or any(key in ci.UNIT_RUNS_WITHOUT_A_REPORT for key in failing) \
                or any(shows_writes_at_once_failing(key, said.get(key, "")) for key in failing):
            return None
        from app.graph import unit_test_against_the_brief

        if unit_test_against_the_brief.supported(root, failing, said):
            return None  # the product is wrong where the brief supports the test: the release says that it fails
        finder = _Finder(root, project)
        files: dict[str, list[str]] = {}
        for key in failing:
            path = finder.file_of(key)
            if path is None or not path.is_file():
                return None
            name = path.relative_to(root.resolve()).as_posix()
            if not unit_test_home.is_a_unit_test_file(root, name):
                return None
            files.setdefault(name, []).append(key)
        held = {finder.file_of(k) for k, outcome in outcomes.items() if outcome != "failed"}
        # A file that also holds a test that did not fail stays, and its failing tests are marked skipped in it
        # (LF.1991). Every mark is made in memory first, so a test that cannot be marked changes nothing.
        marking = {name: keys for name, keys in files.items() if (root / name).resolve() in held}
        rewritten, marks = _the_marks(root, marking, said)
        if rewritten is None:
            return None
        for name in files:
            if name in marking:
                continue
            target = root / FOLDER / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(root / name), str(target))
            moved[name] = {"moved_to": str(target.relative_to(root))}
        for name, (before, after) in rewritten.items():
            originals[name] = before
            (root / name).write_bytes(after)
        if not run_again():
            _put_back(root, moved)
            _restore(root, originals)
            return None
        record = _read(root)
        aside: dict[str, dict[str, str]] = dict(record.get("set_aside") or {})
        for name, keys in files.items():
            for key in keys:
                if name in marking:
                    entry = {"why": WHY_MARKED_AT_RELEASE, "kind": MARKED_AT_RELEASE, "file": name, "moved_to": "",
                             "marked": marks[key]}
                else:
                    entry = dict(aside.get(key) or {"why": WHY_AT_RELEASE, "kind": AT_RELEASE})
                    entry.update(file=name, moved_to=moved[name]["moved_to"])
                entry["first"] = first_line(said.get(key, ""))
                aside[key] = entry
        _write(root, {"seen": record.get("seen") or {}, "set_aside": aside})
        if marks:
            _record_the_marks(root, [{"file": name, "test": key, "marker": marks[key]}
                                     for name, keys in marking.items() for key in keys])
        logger.warning("Set aside at release %d unit test(s) the CI file's unit test step failed on (%d marked "
                       "skipped in their files): %s", len(failing), len(marks), ", ".join(failing[:10]))
        return failing
    except Exception as error:  # noqa: BLE001 - the release says what it said before
        degraded("unit_quarantine.at_release", error)
        _put_back(root, moved)
        _restore(root, originals)
        return None


def not_set_aside_after_all(repo_root: str | Path, failing: list[str]) -> list[str]:
    """Withdraw the set-aside of each of `failing` that was set aside in the run and left in its file, neither moved
    nor marked: the step a stranger runs still runs it, so the release must not say it was set aside. Called with the
    tests the CI file's unit step failed on where `set_aside_failing_at_release` set nothing aside (LF.2015), and with
    every test set aside once it did and the step passed (LF.2023). Returns the names withdrawn; [] when none or off.
    Never raises."""
    if not enabled() or not failing:
        return []
    try:
        from app import ci

        root = Path(repo_root)
        record = _read(root)
        aside: dict[str, dict[str, str]] = dict(record.get("set_aside") or {})
        named = {*failing, *(ci.stable(k) for k in failing)}
        gone = [key for key, entry in aside.items()
                if (key in named or ci.stable(key) in named)
                and not str(entry.get("moved_to") or "") and not entry.get("marked")]
        if gone:
            for key in gone:
                aside.pop(key)
            _write(root, {"seen": record.get("seen") or {}, "set_aside": aside})
            logger.warning("No longer set aside, the CI file's unit step still runs them: %s", ", ".join(gone[:10]))
        return gone
    except Exception as error:  # noqa: BLE001 - the release says what it said before
        degraded("unit_quarantine.not_after_all", error)
        return []


def withdraw_what_passes(repo_root: str | Path) -> list[str]:
    """Withdraw every set-aside test that passes in the product's last unit run, with its count of failures, so the
    release does not say a test was set aside that runs and passes. Returns the names withdrawn. Never raises.

    Measured on three delivered products: unit tests set aside early in the run were fixed or rewritten later, ran and
    passed in the last unit run, and the release still listed them - nine on one product - as set aside. A test moved
    out of its folder is withdrawn only when a test of that name runs and passes again; one marked skipped never does.
    """
    if not enabled():
        return []
    try:
        from app import ci
        from app.stacks import contract

        root = Path(repo_root)
        record = _read(root)
        aside: dict[str, dict[str, str]] = dict(record.get("set_aside") or {})
        if not aside:
            return []
        kept = ci.the_unit_run_kept(root, list((contract.read(root) or {}).get("unit_test") or []))
        outcomes = (kept or {}).get("unit")
        if not isinstance(outcomes, dict):
            outcomes = (ci.unit_outcomes_in_the_pack_s_report(root) or ({}, False))[0]
        by_name: dict[str, set[str]] = {}
        for key, outcome in outcomes.items():
            by_name.setdefault(ci.stable(str(key)), set()).add(str(outcome))
        gone = [key for key in aside if by_name.get(ci.stable(key)) == {"passed"}]
        # One left in its file that the last unit run does not hold at all was removed or renamed since: nothing of it
        # fails on the product as it ships, and the release says it apart, as said earlier (LF.2590).
        absent = {key for key, entry in aside.items()
                  if by_name and ci.stable(key) not in by_name and not entry.get("moved_to") and not entry.get("marked")}
        if absent != {key for key, entry in aside.items() if entry.get("absent")}:
            for key, entry in aside.items():
                entry.pop("absent", None)
                if key in absent:
                    entry["absent"] = "yes"
            _write(root, {"seen": record.get("seen") or {}, "set_aside": aside})
        if gone:
            seen = {k: v for k, v in (record.get("seen") or {}).items() if k not in gone}
            _write(root, {"seen": seen, "set_aside": {k: e for k, e in aside.items() if k not in gone}})
            logger.info("No longer set aside, they pass in the last unit run: %s", ", ".join(gone[:10]))
        return gone
    except Exception as error:  # noqa: BLE001 - the release names them as it did
        degraded("unit_quarantine.withdraw", error)
        return []


def _the_marks(root: Path, marking: dict[str, list[str]], said: dict[str, str]
               ) -> tuple[dict[str, tuple[bytes, bytes]] | None, dict[str, str]]:
    """(each file's bytes before and after its failing tests are marked skipped, each test's marker); (None, {}) when
    any cannot be marked (`unit_test_skip_marks.marked`). Writes nothing."""
    from app import ci
    from app.graph import unit_test_skip_marks

    rewritten: dict[str, tuple[bytes, bytes]] = {}
    marks: dict[str, str] = {}
    for name, keys in marking.items():
        before = (root / name).read_bytes()
        try:
            text = before.decode("utf-8")
        except UnicodeDecodeError:
            return None, {}
        for key in keys:
            done = unit_test_skip_marks.marked(text, name, key.rsplit(ci.WHERE, 1)[-1],
                                               first_line(said.get(key, "")))
            if done is None:
                return None, {}
            text, marks[key] = done
        rewritten[name] = (before, text.encode("utf-8"))
    return rewritten, marks


def _restore(root: Path, originals: dict[str, bytes]) -> None:
    for name, before in originals.items():
        try:
            (root / name).write_bytes(before)
        except OSError:
            logger.warning("Could not restore the unit test file %s", name)


def _record_the_marks(root: Path, marks: list[dict[str, str]]) -> None:
    """Add `marks` to `MARKED`, one entry per file and test, as a moved file is recorded where it went."""
    new = {(m["file"], m["test"]) for m in marks}
    kept = [m for m in marked_skipped(root) if (m.get("file"), m.get("test")) not in new]
    (root / MARKED).parent.mkdir(parents=True, exist_ok=True)
    (root / MARKED).write_text(json.dumps({"marked": kept + marks}, indent=1) + "\n", encoding="utf-8")


def marked_skipped(repo_root: str | Path) -> list[dict[str, str]]:
    """Each unit test marked skipped in its own file at release: {file, test, marker}; [] when none."""
    try:
        found = json.loads((Path(repo_root) / MARKED).read_text(encoding="utf-8")).get("marked") or []
        return [m for m in found if isinstance(m, dict)]
    except (OSError, ValueError, AttributeError):
        return []


def _named(name: str, entry: dict[str, str]) -> str:
    where = f" (moved to {entry['moved_to']})" if str(entry.get("moved_to") or "").startswith(FOLDER) else ""
    if entry.get("marked"):
        where = f" (marked skipped in {entry.get('file')})"
    first = f": {entry['first']}" if entry.get("first") else ""
    return f"{name}{where}{first}"


def release_note(repo_root: str | Path) -> list[str]:
    """The release's notes naming each unit test set aside and where its file is; [] when none or off."""
    aside = set_aside(repo_root)
    if not aside:
        return []
    notes = []
    absent = sorted(name for name, entry in aside.items() if entry.get("absent"))
    aside = {name: entry for name, entry in aside.items() if name not in absent}
    at_release = (DID_NOT_COMPILE, AT_RELEASE, MARKED_AT_RELEASE)
    for why, failed in ((WHY, {n: e for n, e in aside.items() if e.get("kind") not in at_release}),
                        (WHY_AT_RELEASE, {n: e for n, e in aside.items() if e.get("kind") == AT_RELEASE}),
                        (WHY_MARKED_AT_RELEASE, {n: e for n, e in aside.items()
                                                 if e.get("kind") == MARKED_AT_RELEASE})):
        if not failed:
            continue
        each = "; ".join(_named(name, e) for name, e in list(failed.items())[:6])
        more = f"; and {len(failed) - 6} more" if len(failed) > 6 else ""
        notes.append(f"{len(failed)} {SET_ASIDE} {why}: {each}{more}."[:1200])
    uncompiled = {name: e for name, e in aside.items() if e.get("kind") == DID_NOT_COMPILE}
    if uncompiled:
        each = "; ".join(f"`{name}` (moved to {e.get('moved_to')}): {e.get('why')}" for name, e in uncompiled.items())
        notes.append(f"{len(uncompiled)} {FILES_SET_ASIDE} {each}."[:1200])
    if absent:
        from app.completion_verdict import SAID_EARLIER

        notes.append((f"{SAID_EARLIER}: {len(absent)} unit test(s) set aside in the run are no longer among the "
                      f"product's unit tests: " + "; ".join(absent[:6])
                      + (f"; and {len(absent) - 6} more" if len(absent) > 6 else "") + ".")[:1200])
    return [*notes, *_the_data_left_behind_note(Path(repo_root))]


__all__ = ["AT_RELEASE", "DID_NOT_COMPILE", "FILES_SET_ASIDE", "FOLDER", "LEAVES_DATA", "LEFT_BEHIND", "MARKED",
           "MARKED_AT_RELEASE", "ON_BY_DEFAULT",
           "SET_ASIDE", "STORE", "TIMES", "WHY", "WHY_AT_RELEASE", "WHY_MARKED_AT_RELEASE", "after_a_green_measurement",
           "enabled", "finder", "first_line", "marked_skipped", "not_set_aside_after_all", "raised_beside_a_green_suite",
           "record_the_data_left_behind", "release_note", "set_aside",
           "set_aside_failing_at_release", "set_aside_what_does_not_compile", "the_file_a_name_points_to",
           "withdraw_what_passes", "without_those_set_aside"]


declare_switch(
    "UNIT_TEST_QUARANTINE", "Unit test signal",
    on=(
        "deep review 11-18 (B6): built switches go on, measured against the scored runs before them; off at once if "
        "a run it fires in loses a hidden test or takes 1.5x its family's 5-run active minutes (docs/measuring.md "
        "M15)"
    ),
    review_by="2027-01-15",
)
