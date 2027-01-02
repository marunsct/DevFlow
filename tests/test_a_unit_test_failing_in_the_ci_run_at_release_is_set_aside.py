"""A unit test the run sets aside is one the CI file it ships no longer runs, whatever its runner calls it.

Measured on three runs, each refused at release while its product passed every hidden test: the CI file's unit step
failed on tests the set-aside could not find, because the runner's report named each test differently from its file:

- Surefire (a Java service) named each test by its class, so 26 tests of one class were set aside by name and the
  class stayed in the test folder;
- Node's JUnit reporter (a web project) named the file as the sandbox saw it, `/workspace/<project>/tests/...`;
- Vitest (a page with a service) named the file twice, as the suite around the test and as its class, with no `file`.

Now the file is found from each of those names, and at release the unit tests the CI step fails on beside a green
locked suite are set aside the same way and the step runs once more.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import pytest

from app import ci, completion_verdict
from app.acceptance import stranger_replay, suite
from app.acceptance.criteria import number
from app.graph import delivery, release_with_failing_unit_tests
from app.graph import unit_test_quarantine as quarantine
from app.stacks import contract, pack_named
from app.stacks.release import ci_workflow
from app.tools import version_control

_BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
W = ci.WHERE


@pytest.fixture
def quarantine_on(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "off")


def _a_project(root: Path, pack_name: str, project: str, tests: dict[str, str], reports: str, *,
               passed: int = 3, failed: int = 0) -> None:
    """A project of `pack_name` with its CI file, its unit test files and a locked suite measured passed/failed."""
    pack = pack_named(pack_name)
    contract.write(root, pack, project, "Notes")
    for path, source in tests.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(source)
    workflow = root / ".github" / "workflows" / f"{project}.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(ci_workflow(pack, project, "Notes"))
    suite.save_criteria(root, number("# Brief\n## Features\n- Add a note\n"))
    spec = root / project / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True)
    spec.write_text("test('[AC-1] adds', ()=>{});\n")
    suite.lock(root)
    (root / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": passed, "failed": failed}))
    (root / project / reports).mkdir(parents=True)


def _the_ci_run_s(gaps: list[str]) -> list[str]:
    """The gaps of the CI file's run: the projects here have no README, which is a gap of its own."""
    return [gap for gap in gaps if "the CI file's test command" in gap]


def _set_aside_in_two_product_states(root: Path, outcomes: dict[str, str], project: str) -> list[str] | None:
    quarantine.after_a_green_measurement(root, outcomes, "state-1", project)
    return quarantine.after_a_green_measurement(root, outcomes, "state-2", project)


# --- a Java service: Surefire names a test by its class ----------------------------------------------------------

_TESTS = "notes-api/src/test/java/app/notes_api"
_CONTROLLER_TEST = f"{_TESTS}/NoteControllerTest.java"
_STORE_TEST = f"{_TESTS}/NoteStoreTest.java"
_CLASS = "app.notes_api.NoteControllerTest"
_CONTEXT_FAILS = "ApplicationContext failure threshold (1) exceeded: skipping repeated attempt to load context"


def _a_java_service(root: Path, *, suite_failed: int = 0) -> None:
    _a_project(root, "java-spring-api", "notes-api",
               {_CONTROLLER_TEST: "class NoteControllerTest {}\n", _STORE_TEST: "class NoteStoreTest {}\n"},
               "target/surefire-reports", passed=3 - suite_failed, failed=suite_failed)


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


def test_so_is_one_of_a_product_continued_from_a_finished_run(tmp_path, quarantine_on, monkeypatch):
    """M2.16: a later part's stale unit test failed the CI step beside a green suite and was not set aside: the run had
    no record of how its project is tested, so the step was not known as the unit tests' own."""
    from app.server.change_request_runs import seed_from_run

    monkeypatch.setenv("CHANGE_REQUEST_RUNS", "on")
    finished, root = tmp_path / "finished", tmp_path / "new"
    finished.mkdir(), root.mkdir()
    _a_java_service(finished)
    version_control.initialise_repository(finished)
    version_control.commit_all(finished, "The part before")
    seed_from_run(root, finished, "the-part-before")
    suite.save_criteria(root, number("# Brief\n## Features\n- Add a note\n"))
    suite.lock(root)
    (root / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": 3, "failed": 0}))
    (root / "notes-api" / "target" / "surefire-reports").mkdir(parents=True, exist_ok=True)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(root, runner=_Maven(root)))

    assert gaps == [] and (root / quarantine.FOLDER / _CONTROLLER_TEST).is_file()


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

    assert _set_aside_in_two_product_states(tmp_path, outcomes, "notes-api") == []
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


# --- a Node web project: the report names the file by the sandbox's path -----------------------------------------

_MAIN_TEST = "bookmarks/tests/main.test.js"
_FAILING = "shows a title as typed"
_SAID = "Expected values to be strictly equal"
_JS_BEFORE = """import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

describe('rendering', () => {
  it('shows a title as typed', () => {
    assert.strictEqual(render('<b>'), '&lt;b&gt;');
  });

  it('shows a tag as typed', () => {
    assert.strictEqual(render('x'), 'x');
  });
});
"""


class _NodeTest:
    """`npm test` as Node's runner reports it: each test's file as the sandbox sees it; a test under `it.skip` skips."""

    def __init__(self, root: Path, where: str) -> None:
        self.root, self.where = root, where
        self.ran = 0

    def __call__(self, argv, category, working_directory):
        self.ran += 1
        skipped = f"it.skip('{_FAILING}'" in (self.root / _MAIN_TEST).read_text()
        failing = "<skipped/>" if skipped else f"<failure message='{_SAID}'>{_SAID}</failure>"
        cases = (f"<testcase name='{_FAILING}' classname='rendering' file='{self.where}'>{failing}</testcase>"
                 f"<testcase name='shows a tag as typed' classname='rendering' file='{self.where}'/>")
        (self.root / "bookmarks" / "test-results" / "unit.xml").write_text(f"<testsuites>{cases}</testsuites>")
        return {"returncode": 0 if skipped else 1, "stdout": "fail 1"}


def _a_node_web_project(root: Path) -> None:
    _a_project(root, "fullstack-node", "bookmarks", {_MAIN_TEST: _JS_BEFORE}, "test-results")


def test_a_failing_test_its_report_names_by_the_sandbox_s_path_is_marked_skipped_and_the_ci_run_passes(
        tmp_path, quarantine_on):
    _a_node_web_project(tmp_path)
    node = _NodeTest(tmp_path, f"/workspace/{_MAIN_TEST}")

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=node))

    assert gaps == []
    assert node.ran == 2
    assert (tmp_path / _MAIN_TEST).read_text() == _JS_BEFORE.replace(f"it('{_FAILING}'", f"it.skip('{_FAILING}'")
    notes = quarantine.release_note(tmp_path)
    assert len(notes) == 1 and _FAILING in notes[0] and _MAIN_TEST in notes[0] and _SAID in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


@pytest.mark.parametrize("where", [
    f"/elsewhere/{_MAIN_TEST}",  # not under the sandbox's mount
    "/workspace/bookmarks/tests/other.test.js",  # under it, but no such file
    f"/workspace/../{_MAIN_TEST}",  # out of the mount
])
def test_a_report_path_that_names_no_file_of_the_workspace_sets_nothing_aside(tmp_path, quarantine_on, where):
    _a_node_web_project(tmp_path)
    node = _NodeTest(tmp_path, where)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=node))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert node.ran == 1
    assert (tmp_path / _MAIN_TEST).read_text() == _JS_BEFORE
    assert quarantine.release_note(tmp_path) == []


def test_a_test_counted_beside_a_green_suite_by_its_sandbox_path_moves_its_file_once_set_aside(tmp_path,
                                                                                                quarantine_on):
    """The sprint's own count finds the file the same way: a file whose every test failed twice is moved."""
    _a_node_web_project(tmp_path)
    key = f"/workspace/{_MAIN_TEST} › {_FAILING}"

    assert _set_aside_in_two_product_states(tmp_path, {key: "failed"}, "bookmarks") == []
    assert quarantine.set_aside(tmp_path)[key]["file"] == _MAIN_TEST
    assert (tmp_path / quarantine.FOLDER / _MAIN_TEST).is_file()
    assert not (tmp_path / _MAIN_TEST).exists()


def _a_workspace_named_after_its_run(tmp_path: Path) -> Path:
    """A workspace folder whose name carries a per-run value, as each run's own workspace does."""
    root = tmp_path / f"workspace-run-{uuid.uuid4()}"
    root.mkdir()
    return root


def test_a_failing_test_its_report_names_by_the_workspace_s_own_path_is_marked_skipped_and_the_ci_run_passes(
        tmp_path, quarantine_on):
    """Measured on a service run: the unit report named each file by the workspace's absolute path, whose per-run
    part the recorded key had replaced; no rule found the file, and the CI file shipped with its unit step red."""
    root = _a_workspace_named_after_its_run(tmp_path)
    _a_node_web_project(root)
    node = _NodeTest(root, f"{root}/{_MAIN_TEST}")

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(root, runner=node))

    assert gaps == []
    assert node.ran == 2
    assert (root / _MAIN_TEST).read_text() == _JS_BEFORE.replace(f"it('{_FAILING}'", f"it.skip('{_FAILING}'")
    notes = quarantine.release_note(root)
    assert len(notes) == 1 and _FAILING in notes[0] and _MAIN_TEST in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


def test_a_test_counted_by_the_workspace_s_own_path_moves_its_file_once_set_aside(tmp_path, quarantine_on):
    root = _a_workspace_named_after_its_run(tmp_path)
    _a_node_web_project(root)
    key = f"{ci.stable(f'{root}/{_MAIN_TEST}')}{W}{_FAILING}"

    assert _set_aside_in_two_product_states(root, {key: "failed"}, "bookmarks") == []
    assert quarantine.set_aside(root)[key]["file"] == _MAIN_TEST
    assert (root / quarantine.FOLDER / _MAIN_TEST).is_file()


def test_a_path_of_another_workspace_named_after_its_run_names_no_file(tmp_path, quarantine_on):
    root = _a_workspace_named_after_its_run(tmp_path)
    _a_node_web_project(root)
    node = _NodeTest(root, f"{tmp_path}/other-run-{uuid.uuid4()}/{_MAIN_TEST}")

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(root, runner=node))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert (root / _MAIN_TEST).read_text() == _JS_BEFORE


# --- a page with a service: Vitest names the file as the suite and the class -------------------------------------

_PAGE_TEST = "bookmarks/tests/client/ui.test.js"
_SERVICE_TEST = "bookmarks/tests/test_main.py"
_PAGE_FAILING = "does not show Saved on validation failure"
_SERVICE_FAILING = "test_exception_handler_returns_generic_json"
_PAGE_KEY = f"tests/client/ui.test.js › tests/client/ui.test.js › save feedback > {_PAGE_FAILING}"
_PAGE_OUTCOMES = {_PAGE_KEY: "failed",
                  "tests/client/ui.test.js › tests/client/ui.test.js › save feedback > shows Saved after a save": "passed"}
_PAGE_BEFORE = """import { describe, it, expect } from 'vitest';

describe('save feedback', () => {
  it('shows Saved after a save', async () => {
    expect(1).toBe(1);
  });

  it('does not show Saved on validation failure', async () => {
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });
});
"""
_SERVICE_BEFORE = """from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    assert client.get("/health").status_code == 200


def test_exception_handler_returns_generic_json(client: TestClient):
    assert client.get("/boom").status_code == 500
"""


class _NpmTest:
    """`npm test` running Vitest then pytest into one report, as their JUnit reporters write it; a skipped test skips."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.ran = 0

    def __call__(self, argv, category, working_directory):
        self.ran += 1
        page_skipped = f"it.skip('{_PAGE_FAILING}'" in (self.root / _PAGE_TEST).read_text()
        service_skipped = "@pytest.mark.skip" in (self.root / _SERVICE_TEST).read_text()
        page_case = "<skipped/>" if page_skipped else "<failure message='expected spy not to be called'/>"
        service_case = "<skipped/>" if service_skipped else "<failure message='assert 200 == 500'/>"
        file = "tests/client/ui.test.js"
        report = (
            f"<testsuites><testsuite name='{file}'>"
            f"<testcase classname='{file}' name='save feedback &gt; shows Saved after a save'/>"
            f"<testcase classname='{file}' name='save feedback &gt; {_PAGE_FAILING}'>{page_case}</testcase>"
            "</testsuite><testsuite name='pytest'>"
            "<testcase classname='tests.test_main' name='test_health_endpoint'/>"
            f"<testcase classname='tests.test_main' name='{_SERVICE_FAILING}'>{service_case}</testcase>"
            "</testsuite></testsuites>"
        )
        (self.root / "bookmarks" / "test-results" / "unit.xml").write_text(report)
        passed = page_skipped and service_skipped
        return {"returncode": 0 if passed else 1, "stdout": "" if passed else "1 failed"}


def _a_page_with_a_service(root: Path, page: str = _PAGE_BEFORE, service: str = _SERVICE_BEFORE) -> None:
    _a_project(root, "fullstack-page-fastapi", "bookmarks", {_PAGE_TEST: page, _SERVICE_TEST: service},
               "test-results", passed=47)


def test_both_failing_tests_are_marked_skipped_in_their_files_and_the_ci_run_passes(tmp_path, quarantine_on):
    _a_page_with_a_service(tmp_path)
    npm = _NpmTest(tmp_path)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=npm))

    assert gaps == []
    assert npm.ran == 2
    assert f"it.skip('{_PAGE_FAILING}'" in (tmp_path / _PAGE_TEST).read_text()
    assert "@pytest.mark.skip(reason=" in (tmp_path / _SERVICE_TEST).read_text()
    assert "it('shows Saved after a save'" in (tmp_path / _PAGE_TEST).read_text(), "the passing test still runs"
    notes = quarantine.release_note(tmp_path)
    assert len(notes) == 1 and _PAGE_TEST in notes[0] and _SERVICE_TEST in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


def test_a_test_counted_by_its_suite_file_names_its_file_once_set_aside(tmp_path, quarantine_on):
    """The run's own count names the file too, where the measured record said none."""
    _a_page_with_a_service(tmp_path)

    _set_aside_in_two_product_states(tmp_path, _PAGE_OUTCOMES, "bookmarks")

    assert quarantine.set_aside(tmp_path)[_PAGE_KEY]["file"] == _PAGE_TEST
    assert (tmp_path / _PAGE_TEST).is_file(), "a file holding a passing test stays"


def test_a_test_set_aside_in_the_run_that_the_ci_run_still_fails_on_is_no_longer_claimed(tmp_path, quarantine_on):
    """Set aside in the run but left in its file, and not markable at release (its title twice): the CI file's step
    still runs it and fails, so the release does not say it was set aside; the replay's gap blocks."""
    _a_page_with_a_service(tmp_path, _PAGE_BEFORE + f"it('{_PAGE_FAILING}', () => {{}});\n", _SERVICE_BEFORE.replace(
        f"def {_SERVICE_FAILING}", f"@pytest.mark.skip(reason='kept')\ndef {_SERVICE_FAILING}"))
    _set_aside_in_two_product_states(tmp_path, _PAGE_OUTCOMES, "bookmarks")
    npm = _NpmTest(tmp_path)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=npm))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert npm.ran == 1
    assert not any(_PAGE_FAILING in note for note in quarantine.release_note(tmp_path))
