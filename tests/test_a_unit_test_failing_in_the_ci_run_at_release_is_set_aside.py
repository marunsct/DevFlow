"""A unit test the run sets aside is one the CI file it ships no longer runs, whatever its runner calls it.

Measured on a service run: its runner's report named each test by its class, not its file, so 26 tests of one class
were set aside by name and the class stayed in the test folder; at release the stranger replay ran the CI file's unit
step, it failed on that class, and a product that passed every hidden test was refused as not deliverable. Now the
file is found from the class's name, and at release the unit tests the CI step fails on beside a green locked suite
are set aside the same way and the step runs once more.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app import ci, completion_verdict
from app.acceptance import stranger_replay, suite
from app.acceptance.criteria import number
from app.graph import delivery, release_with_failing_unit_tests
from app.graph import unit_test_quarantine as quarantine
from app.stacks import contract, pack_named
from app.stacks.release import ci_workflow

_BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
W = ci.WHERE
_TESTS = "notes-api/src/test/java/app/notes_api"
_CONTROLLER_TEST = f"{_TESTS}/NoteControllerTest.java"
_STORE_TEST = f"{_TESTS}/NoteStoreTest.java"
_CLASS = "app.notes_api.NoteControllerTest"
_CONTEXT_FAILS = "ApplicationContext failure threshold (1) exceeded: skipping repeated attempt to load context"


def _a_java_service(tmp_path: Path, *, suite_failed: int = 0) -> None:
    """A Spring service with its CI file, two unit test classes and a locked suite measured with `suite_failed`."""
    pack = pack_named("java-spring-api")
    contract.write(tmp_path, pack, "notes-api", "Notes")
    (tmp_path / _TESTS).mkdir(parents=True)
    (tmp_path / _CONTROLLER_TEST).write_text("class NoteControllerTest {}\n")
    (tmp_path / _STORE_TEST).write_text("class NoteStoreTest {}\n")
    workflow = tmp_path / ".github" / "workflows" / "notes-api.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(ci_workflow(pack, "notes-api", "Notes"))
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n"))
    spec = tmp_path / "notes-api" / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True)
    spec.write_text("test('[AC-1] adds', ()=>{});\n")
    suite.lock(tmp_path)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": 3 - suite_failed,
                                                          "failed": suite_failed}))
    (tmp_path / "notes-api" / "target" / "surefire-reports").mkdir(parents=True)


class _Maven:
    """`mvn test` as Surefire runs it: one report per test class still in the test folder; it fails when one fails."""

    def __init__(self, root: Path, *, store_test_fails: bool = False, controller_has_a_passing_test: bool = False,
                 fails_anyway: bool = False) -> None:
        self.root, self.store_test_fails, self.fails_anyway = root, store_test_fails, fails_anyway
        self.controller_has_a_passing_test = controller_has_a_passing_test
        self.ran: list[list[str]] = []

    def __call__(self, argv, category, working_directory):
        self.ran.append(list(argv))
        reports = self.root / "notes-api" / "target" / "surefire-reports"
        failed = False
        if (self.root / _CONTROLLER_TEST).exists():
            cases = "".join(
                f"<testcase name='{name}' classname='{_CLASS}'><error message='{_CONTEXT_FAILS}' "
                f"type='java.lang.IllegalStateException'>{_CONTEXT_FAILS}\n\tat org.springframework</error></testcase>"
                for name in ("createsANote", "rejectsABlankTitle"))
            if self.controller_has_a_passing_test:
                cases += f"<testcase name='listsNotes' classname='{_CLASS}'/>"
            (reports / f"TEST-{_CLASS}.xml").write_text(f"<testsuite name='{_CLASS}'>{cases}</testsuite>")
            failed = True
        store = "<failure message='expected 2 but was 3'>expected 2 but was 3</failure>" if self.store_test_fails else ""
        (reports / "TEST-app.notes_api.NoteStoreTest.xml").write_text(
            "<testsuite name='app.notes_api.NoteStoreTest'><testcase name='keepsNotes' "
            f"classname='app.notes_api.NoteStoreTest'>{store}</testcase></testsuite>")
        failed = failed or self.store_test_fails or self.fails_anyway
        return {"returncode": 1 if failed else 0, "stdout": "[ERROR] Tests run: 3, Failures: 0, Errors: 2"}


def _the_ci_run_s(gaps: list[str]) -> list[str]:
    """The gaps of the CI file's run: the service here has no README, which is a gap of its own."""
    return [gap for gap in gaps if "the CI file's test command" in gap]


@pytest.fixture
def quarantine_on(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "off")


def test_a_class_named_by_its_runner_failing_beside_a_green_suite_leaves_the_ci_run_and_is_named(
        tmp_path, quarantine_on):
    _a_java_service(tmp_path)
    maven = _Maven(tmp_path)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=maven))

    assert gaps == []
    assert maven.ran == [["mvn", "-q", "-B", "test"], ["mvn", "-q", "-B", "test"]]
    assert not (tmp_path / _CONTROLLER_TEST).exists()
    assert (tmp_path / quarantine.FOLDER / _CONTROLLER_TEST).is_file()
    assert (tmp_path / _STORE_TEST).is_file(), "a class that passed stays in the CI run"
    notes = quarantine.release_note(tmp_path)
    assert len(notes) == 1
    assert "createsANote" in notes[0] and "rejectsABlankTitle" in notes[0]
    assert "ApplicationContext failure threshold" in notes[0], "the first failure line is named"
    assert "project's own unit tests" in notes[0] and quarantine.FOLDER in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


@pytest.mark.parametrize("product", [
    {"store_test_fails": True},  # a failure in a class whose file stays: the step would fail again
    {"controller_has_a_passing_test": True},  # a passing test would leave with its file
    {"fails_anyway": True},  # the step still fails once the failing class is aside
])
def test_a_ci_run_still_failing_or_not_all_named_to_a_file_stays_a_blocking_gap_with_every_file_back(
        tmp_path, quarantine_on, product):
    _a_java_service(tmp_path)
    maven = _Maven(tmp_path, **product)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=maven))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert gaps[0].startswith("At release the stranger replay fails: the CI file's test command fails as written: ")
    assert (tmp_path / _CONTROLLER_TEST).is_file() and (tmp_path / _STORE_TEST).is_file()
    assert quarantine.release_note(tmp_path) == []


def test_beside_a_locked_suite_that_fails_nothing_is_set_aside(tmp_path, quarantine_on):
    _a_java_service(tmp_path, suite_failed=1)
    maven = _Maven(tmp_path)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=maven))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert maven.ran == [["mvn", "-q", "-B", "test"]]
    assert (tmp_path / _CONTROLLER_TEST).is_file()


def test_a_class_named_by_its_runner_set_aside_in_a_second_product_state_has_its_file_moved(tmp_path, quarantine_on):
    _a_java_service(tmp_path)
    where = f"{_CLASS}{W}{_CLASS}"
    outcomes = {f"{where}{W}createsANote": "failed", f"{where}{W}rejectsABlankTitle": "failed",
                f"app.notes_api.NoteStoreTest{W}app.notes_api.NoteStoreTest{W}keepsNotes": "passed"}
    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-1", "notes-api")

    still = quarantine.after_a_green_measurement(tmp_path, outcomes, "state-2", "notes-api")

    assert still == []
    assert not (tmp_path / _CONTROLLER_TEST).exists()
    assert (tmp_path / quarantine.FOLDER / _CONTROLLER_TEST).is_file()
    assert (tmp_path / _STORE_TEST).is_file()


@pytest.mark.parametrize("names, files, expected", [
    ("app.notes.NoteTest › app.notes.NoteTest", ["p/src/test/java/app/notes/NoteTest.java", "p/src/test/java/app/X.java"],
     "p/src/test/java/app/notes/NoteTest.java"),
    ("app.notes.NoteTest$WhenEmpty", ["p/src/test/java/app/notes/NoteTest.java"], "p/src/test/java/app/notes/NoteTest.java"),
    ("tests.test_notes.TestNotes", ["p/tests/test_notes.py", "p/tests/test_other.py"], "p/tests/test_notes.py"),
    ("Notes.Tests.NoteServiceTests", ["p/Notes.Tests/NoteServiceTests.cs"], "p/Notes.Tests/NoteServiceTests.cs"),
    ("app.NoteTest", ["p/a/NoteTest.java", "p/b/NoteTest.java"], None),
    ("Notes › test", ["p/test/notes.test.js", "p/test/test.js"], None),
    ("example.com/notes/store", ["p/store/store_test.go"], None),
])
def test_a_report_s_class_name_points_to_its_one_file_or_to_none(names, files, expected):
    assert quarantine.the_file_a_name_points_to(names, files) == expected


def test_a_test_the_replay_set_aside_no_longer_ships_failing_and_is_named_instead(tmp_path, quarantine_on):
    failing = [f"{_CLASS}{W}{_CLASS}{W}createsANote"]
    (tmp_path / ".harness").mkdir()
    (tmp_path / quarantine.STORE).write_text(json.dumps({"seen": {}, "set_aside": {failing[0]: {
        "why": quarantine.WHY_AT_RELEASE, "kind": quarantine.AT_RELEASE, "file": _CONTROLLER_TEST,
        "moved_to": f"{quarantine.FOLDER}/{_CONTROLLER_TEST}", "first": _CONTEXT_FAILS}}}))
    shipped = release_with_failing_unit_tests.gap(failing)

    gaps = delivery.unit_gaps_after_the_replay(tmp_path, ["a cut", shipped], [], failing)

    assert gaps[0] == "a cut" and len(gaps) == 2
    assert "createsANote" in gaps[1] and "still fail and ship failing" not in gaps[1]
    assert not completion_verdict.is_blocking(gaps[1])


def test_the_new_note_uses_none_of_the_banned_words():
    assert not _BANNED.search(quarantine.WHY_AT_RELEASE)
