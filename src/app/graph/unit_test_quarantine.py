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
in it is set aside at once and the step runs again; only when each failing test's file holds no other test and is
moved, and the step then passes, is that kept. Otherwise every file goes back and the release says what it said
before.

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
#: Characters of a set-aside test's first failure line the release shows.
MOST_FIRST_LINE = 200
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

    def file_of(self, key: str) -> Path | None:
        from app import ci

        if ci.WHERE not in key:
            return None
        where = key.rsplit(ci.WHERE, 1)[0].strip()
        if where not in self._found:
            self._found[where] = self._look(where)
        return self._found[where]

    def _look(self, where: str) -> Path | None:
        for base in (self.root / self.project, self.root):
            candidate = (base / where).resolve()
            if candidate.is_file() and candidate.is_relative_to(self.root.resolve()):
                return candidate
        # A class, not a file: the runner's report names no file (LF.1954).
        if self._files is None:
            from app.stacks import unit_test_home

            self._files = unit_test_home.unit_test_files(self.root)
        named = the_file_a_name_points_to(where, self._files)
        return (self.root / named).resolve() if named else None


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
                if same_file and all(o == "failed" for o in same_file.values()) and not held & set(same_file):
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


def _first_line(message: str) -> str:
    from app.tools.untrusted_text import defanged

    line = next((line.strip() for line in str(message or "").splitlines() if line.strip()), "")
    return defanged(line, MOST_FIRST_LINE).strip()


def set_aside_failing_at_release(repo_root: str | Path, outcomes: dict[str, str], messages: dict[str, str] | None,
                                 run_again: Callable[[], bool], project: str = "") -> list[str] | None:
    """Set aside every unit test failing in the CI file's unit test step at release, beside a locked suite that passed
    in full, and return their names when the step then passes; None when nothing was set aside. Never raises.

    `outcomes` is each unit test's outcome in that step's run, `messages` what each failing test said; `run_again`
    runs the step once more and says whether it passed. Each failing test must be named in a unit test file of the
    project that holds no test that did not fail, so moving the file leaves it out of the step and of every later run;
    a test that shows writes made at once failing is never set aside (`after_a_green_measurement`). When any is not,
    or the step still fails once they are aside, every file goes back where it was and the record is unchanged.
    """
    if not enabled():
        return None
    root = Path(repo_root)
    moved: dict[str, dict[str, str]] = {}
    try:
        from app import ci
        from app.acceptance.concurrent_write_probe import shows_writes_at_once_failing
        from app.stacks import unit_test_home

        said = messages or {}
        failing = sorted(key for key, outcome in outcomes.items() if outcome == "failed")
        if not failing or any(key in ci.UNIT_RUNS_WITHOUT_A_REPORT for key in failing) \
                or any(shows_writes_at_once_failing(key, said.get(key, "")) for key in failing):
            return None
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
        if any((root / name).resolve() in held for name in files):
            return None  # a test that did not fail would leave with its file
        for name in files:
            target = root / FOLDER / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(root / name), str(target))
            moved[name] = {"moved_to": str(target.relative_to(root))}
        if not run_again():
            _put_back(root, moved)
            return None
        record = _read(root)
        aside: dict[str, dict[str, str]] = dict(record.get("set_aside") or {})
        for name, keys in files.items():
            for key in keys:
                entry = dict(aside.get(key) or {"why": WHY_AT_RELEASE, "kind": AT_RELEASE})
                entry.update(file=name, moved_to=moved[name]["moved_to"], first=_first_line(said.get(key, "")))
                aside[key] = entry
        _write(root, {"seen": record.get("seen") or {}, "set_aside": aside})
        logger.warning("Set aside at release %d unit test(s) the CI file's unit test step failed on: %s",
                       len(failing), ", ".join(failing[:10]))
        return failing
    except Exception as error:  # noqa: BLE001 - the release says what it said before
        degraded("unit_quarantine.at_release", error)
        _put_back(root, moved)
        return None


def _named(name: str, entry: dict[str, str]) -> str:
    where = f" (moved to {entry['moved_to']})" if str(entry.get("moved_to") or "").startswith(FOLDER) else ""
    first = f": {entry['first']}" if entry.get("first") else ""
    return f"{name}{where}{first}"


def release_note(repo_root: str | Path) -> list[str]:
    """The release's notes naming each unit test set aside and where its file is; [] when none or off."""
    aside = set_aside(repo_root)
    if not aside:
        return []
    notes = []
    for why, failed in ((WHY, {n: e for n, e in aside.items() if e.get("kind") not in (DID_NOT_COMPILE, AT_RELEASE)}),
                        (WHY_AT_RELEASE, {n: e for n, e in aside.items() if e.get("kind") == AT_RELEASE})):
        if not failed:
            continue
        each = "; ".join(_named(name, e) for name, e in list(failed.items())[:6])
        more = f"; and {len(failed) - 6} more" if len(failed) > 6 else ""
        notes.append(f"{len(failed)} {SET_ASIDE} {why}: {each}{more}."[:1200])
    uncompiled = {name: e for name, e in aside.items() if e.get("kind") == DID_NOT_COMPILE}
    if uncompiled:
        each = "; ".join(f"`{name}` (moved to {e.get('moved_to')}): {e.get('why')}" for name, e in uncompiled.items())
        notes.append(f"{len(uncompiled)} {FILES_SET_ASIDE} {each}."[:1200])
    return notes


__all__ = ["AT_RELEASE", "DID_NOT_COMPILE", "FILES_SET_ASIDE", "FOLDER", "ON_BY_DEFAULT", "SET_ASIDE", "STORE", "TIMES",
           "WHY", "WHY_AT_RELEASE", "after_a_green_measurement", "enabled", "raised_beside_a_green_suite",
           "release_note", "set_aside", "set_aside_failing_at_release", "set_aside_what_does_not_compile",
           "the_file_a_name_points_to", "without_those_set_aside"]


declare_switch(
    "UNIT_TEST_QUARANTINE", "Unit test signal",
    on=(
        "deep review 11-18 (B6): built switches go on, measured against the scored runs before them; off at once if "
        "a run it fires in loses a hidden test or takes 1.5x its family's 5-run active minutes (docs/measuring.md "
        "M15)"
    ),
)
