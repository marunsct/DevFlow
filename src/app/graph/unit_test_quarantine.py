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

Not done: keeping only tests that kill a deliberate change the suite misses needs mutation data per unit test, which
no run records.

A switch: it changes what blocks a run.
"""
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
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


def _the_file(root: Path, project: str, key: str) -> Path | None:
    """The test file a unit outcome's key names, inside the repository; None when the key names none on disk."""
    from app import ci

    if ci.WHERE not in key:
        return None
    where = key.rsplit(ci.WHERE, 1)[0].strip()
    for base in (root / project, root):
        candidate = (base / where).resolve()
        if candidate.is_file() and candidate.is_relative_to(root.resolve()):
            return candidate
    return None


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
        from app import ci
        from app.acceptance.concurrent_write_probe import shows_writes_at_once_failing

        root = Path(repo_root)
        record = _read(root)
        seen: dict[str, list[str]] = {k: list(v) for k, v in (record.get("seen") or {}).items()}
        aside: dict[str, dict[str, str]] = dict(record.get("set_aside") or {})
        failing = sorted(key for key, outcome in outcomes.items() if outcome == "failed")
        held = {key for key in failing if shows_writes_at_once_failing(key, (messages or {}).get(key, ""))}
        still: list[str] = []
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
            path = _the_file(root, project, key)
            if path is not None:
                entry["file"] = str(path.relative_to(root.resolve()))
                where = key.rsplit(ci.WHERE, 1)[0]
                same_file = {k: o for k, o in outcomes.items() if ci.WHERE in k and k.rsplit(ci.WHERE, 1)[0] == where}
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


def release_note(repo_root: str | Path) -> list[str]:
    """The release's notes naming each unit test set aside and where its file is; [] when none or off."""
    aside = set_aside(repo_root)
    if not aside:
        return []
    notes = []
    failed = {name: e for name, e in aside.items() if e.get("kind") != DID_NOT_COMPILE}
    if failed:
        each = "; ".join(f"{name}" + (f" (moved to {e['moved_to']})" if e.get("moved_to", "").startswith(FOLDER) else "")
                         for name, e in list(failed.items())[:6])
        more = f"; and {len(failed) - 6} more" if len(failed) > 6 else ""
        notes.append(f"{len(failed)} {SET_ASIDE} {WHY}: {each}{more}."[:800])
    uncompiled = {name: e for name, e in aside.items() if e.get("kind") == DID_NOT_COMPILE}
    if uncompiled:
        each = "; ".join(f"`{name}` (moved to {e.get('moved_to')}): {e.get('why')}" for name, e in uncompiled.items())
        notes.append(f"{len(uncompiled)} {FILES_SET_ASIDE} {each}."[:1200])
    return notes


__all__ = ["DID_NOT_COMPILE", "FILES_SET_ASIDE", "FOLDER", "ON_BY_DEFAULT", "SET_ASIDE", "STORE", "TIMES", "WHY",
           "after_a_green_measurement", "enabled", "raised_beside_a_green_suite", "release_note", "set_aside",
           "set_aside_what_does_not_compile", "without_those_set_aside"]


declare_switch(
    "UNIT_TEST_QUARANTINE", "Unit test signal",
    on=(
        "deep review 11-18 (B6): built switches go on, measured against the scored runs before them; off at once if "
        "a run it fires in loses a hidden test or takes 1.5x its family's 5-run active minutes (docs/measuring.md "
        "M15)"
    ),
)
