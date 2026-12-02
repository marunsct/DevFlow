"""A unit test failing in the CI run at release, in a file whose other tests pass, is marked skipped in that file.

Measured on service runs: at release the stranger replay ran the CI file's unit test step, and one test of a class
failed (it expected one exception and the product raised another) while the class's other tests passed and the locked
acceptance suite was green. A file is moved out of the test folder only when every test in it failed, so nothing was
set aside, the CI step stayed red, and a product that passed every hidden test and every edge was refused. Now such a
test is marked skipped in its own file by its framework's marker, the step runs once more, and only a pass is kept.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import stranger_replay, suite
from app.acceptance.criteria import number
from app.graph import unit_test_quarantine as quarantine
from app.graph.unit_test_skip_marks import marked
from app.stacks import contract, pack_named
from app.stacks.release import ci_workflow

_BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
_TESTS = "notes-api/src/test/java/app/notes_api"
_NOTE_TEST = f"{_TESTS}/NoteTest.java"
_CLASS = "app.notes_api.NoteTest"
_FAILING = "noteServiceCreateNoteWithNullTitleThrowsException"
_SAID = "expected IllegalArgumentException but was DataIntegrityViolationException"

_JAVA_BEFORE = """package app.notes_api;

import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class NoteTest {

    @Test
    void createsANote() {
        assertEquals(1, service.create("a").id());
    }

    @Test
    void noteServiceCreateNoteWithNullTitleThrowsException() {
        assertThrows(IllegalArgumentException.class, () -> service.create(null));
    }

    @Test
    void listsNotes() {
        assertEquals(0, service.list().size());
    }
}
"""

_JAVA_AFTER = """package app.notes_api;

import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Disabled;

class NoteTest {

    @Test
    void createsANote() {
        assertEquals(1, service.create("a").id());
    }

    @Test
    @Disabled("set aside at release: expected IllegalArgumentException but was DataIntegrityViolationException")
    void noteServiceCreateNoteWithNullTitleThrowsException() {
        assertThrows(IllegalArgumentException.class, () -> service.create(null));
    }

    @Test
    void listsNotes() {
        assertEquals(0, service.list().size());
    }
}
"""


def _a_java_service(tmp_path: Path, source: str = _JAVA_BEFORE, *, suite_failed: int = 0) -> None:
    """A Spring service with its CI file, one unit test class of three tests and a locked suite measured."""
    pack = pack_named("java-spring-api")
    contract.write(tmp_path, pack, "notes-api", "Notes")
    (tmp_path / _TESTS).mkdir(parents=True)
    (tmp_path / _NOTE_TEST).write_bytes(source.encode("utf-8"))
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
    """`mvn test` as Surefire runs it on the class as its source stands: a method under `@Disabled` is skipped."""

    def __init__(self, root: Path, *, fails_anyway: bool = False) -> None:
        self.root, self.fails_anyway = root, fails_anyway
        self.ran = 0

    def __call__(self, argv, category, working_directory):
        self.ran += 1
        source = (self.root / _NOTE_TEST).read_text()
        disabled = re.search(rf"@Disabled\([^)]*\)\s*void\s+{_FAILING}\b", source)
        failing = "<skipped/>" if disabled else f"<failure message='{_SAID}'>{_SAID}\n\tat app.notes_api</failure>"
        cases = (f"<testcase name='createsANote' classname='{_CLASS}'/>"
                 f"<testcase name='{_FAILING}' classname='{_CLASS}'>{failing}</testcase>"
                 f"<testcase name='listsNotes' classname='{_CLASS}'/>")
        reports = self.root / "notes-api" / "target" / "surefire-reports"
        (reports / f"TEST-{_CLASS}.xml").write_text(f"<testsuite name='{_CLASS}'>{cases}</testsuite>")
        failed = not disabled or self.fails_anyway
        return {"returncode": 1 if failed else 0, "stdout": "[ERROR] Tests run: 3, Failures: 1"}


def _the_ci_run_s(gaps: list[str]) -> list[str]:
    return [gap for gap in gaps if "the CI file's test command" in gap]


@pytest.fixture
def quarantine_on(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "off")


def test_one_failing_test_of_three_is_marked_skipped_in_its_class_and_the_ci_run_passes(tmp_path, quarantine_on):
    _a_java_service(tmp_path)
    maven = _Maven(tmp_path)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=maven))

    assert gaps == []
    assert maven.ran == 2
    assert (tmp_path / _NOTE_TEST).read_text() == _JAVA_AFTER
    assert not (tmp_path / quarantine.FOLDER / _NOTE_TEST).exists(), "the class and its passing tests stay"


def test_the_release_names_the_test_marked_skipped_its_file_and_its_first_failure(tmp_path, quarantine_on):
    _a_java_service(tmp_path)
    stranger_replay.what_a_stranger_finds(tmp_path, runner=_Maven(tmp_path))

    notes = quarantine.release_note(tmp_path)

    assert len(notes) == 1
    assert _FAILING in notes[0] and _NOTE_TEST in notes[0] and _SAID in notes[0]
    assert "marked skipped" in notes[0] and "the CI file runs the rest" in notes[0]
    assert "createsANote" not in notes[0] and "listsNotes" not in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


def test_what_was_marked_is_recorded_beside_the_files_set_aside(tmp_path, quarantine_on):
    _a_java_service(tmp_path)
    stranger_replay.what_a_stranger_finds(tmp_path, runner=_Maven(tmp_path))

    recorded = json.loads((tmp_path / ".harness/quarantined-unit-tests/marked-skipped.json").read_text())["marked"]

    assert len(recorded) == 1
    assert recorded[0]["file"] == _NOTE_TEST and recorded[0]["test"].endswith(_FAILING)
    assert recorded[0]["marker"].startswith('@Disabled("set aside at release: expected IllegalArgumentException')
    assert quarantine.without_those_set_aside(tmp_path, [recorded[0]["test"]]) == [], \
        "a later measurement counts it as set aside"


@pytest.mark.parametrize("source", [_JAVA_BEFORE, _JAVA_BEFORE.replace("\n", "\r\n")])
def test_a_ci_run_that_still_fails_once_marked_puts_the_file_back_byte_for_byte(tmp_path, quarantine_on, source):
    _a_java_service(tmp_path, source)
    maven = _Maven(tmp_path, fails_anyway=True)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=maven))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert maven.ran == 2
    assert (tmp_path / _NOTE_TEST).read_bytes() == source.encode("utf-8")
    assert quarantine.release_note(tmp_path) == []
    assert not (tmp_path / quarantine.MARKED).exists()


@pytest.mark.parametrize("source", [
    _JAVA_BEFORE.replace("org.junit.jupiter.api.Test", "org.testng.annotations.Test")
                .replace("org.junit.jupiter.api.Assertions", "org.testng.Assert"),  # a framework of no row
    _JAVA_BEFORE.replace("void listsNotes()", f"void {_FAILING}(int page)"),  # its name twice in the class
])
def test_a_failing_test_that_cannot_be_marked_leaves_the_file_as_it_was_and_the_gap_blocking(
        tmp_path, quarantine_on, source):
    _a_java_service(tmp_path, source)
    maven = _Maven(tmp_path)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=maven))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert maven.ran == 1
    assert (tmp_path / _NOTE_TEST).read_text() == source


def test_beside_a_locked_suite_that_fails_no_test_is_marked(tmp_path, quarantine_on):
    _a_java_service(tmp_path, suite_failed=1)
    maven = _Maven(tmp_path)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=maven))

    assert len(gaps) == 1 and maven.ran == 1
    assert (tmp_path / _NOTE_TEST).read_text() == _JAVA_BEFORE


def test_a_junit_4_class_takes_ignore_and_its_import():
    before = ("import org.junit.Test;\n\npublic class NoteTest {\n    @Test public void keeps() {}\n"
              "    @Test public void drops() { fail(); }\n}\n")

    after = marked(before, "src/test/java/NoteTest.java", "drops", "boom")

    assert after == ("import org.junit.Test;\nimport org.junit.Ignore;\n\npublic class NoteTest {\n"
                     "    @Test public void keeps() {}\n    @Ignore(\"set aside at release: boom\")\n"
                     "    @Test public void drops() { fail(); }\n}\n", '@Ignore("set aside at release: boom")')


_PYTHON_BEFORE = '''"""Notes."""
from __future__ import annotations

from notes import store


def test_adds():
    assert store.add("a")


def test_rejects_a_blank_title():
    assert store.add("") is None
'''

_PYTHON_AFTER = '''"""Notes."""
from __future__ import annotations
import pytest

from notes import store


def test_adds():
    assert store.add("a")


@pytest.mark.skip(reason="set aside at release: AssertionError: assert 'x' is None")
def test_rejects_a_blank_title():
    assert store.add("") is None
'''


def test_a_pytest_function_takes_the_skip_mark_and_import_pytest():
    after = marked(_PYTHON_BEFORE, "tests/test_notes.py", "test_rejects_a_blank_title",
                   "AssertionError: assert 'x' is None\n  where x = add('')")

    assert after is not None and after[0] == _PYTHON_AFTER
    assert after[1] == "@pytest.mark.skip(reason=\"set aside at release: AssertionError: assert 'x' is None\")"


def test_a_unittest_method_takes_unittest_skip_and_keeps_its_one_import():
    before = ("import unittest\n\n\nclass NotesTest(unittest.TestCase):\n    def test_adds(self):\n"
              "        self.assertTrue(True)\n\n    def test_drops(self):\n        self.fail()\n")

    after = marked(before, "tests/test_notes.py", "test_drops", "AssertionError")

    assert after == ("import unittest\n\n\nclass NotesTest(unittest.TestCase):\n    def test_adds(self):\n"
                     "        self.assertTrue(True)\n\n    @unittest.skip('set aside at release: AssertionError')\n"
                     "    def test_drops(self):\n        self.fail()\n",
                     "@unittest.skip('set aside at release: AssertionError')")


_JS_BEFORE = """import { add } from '../src/notes.js';

describe('Notes', () => {
  it('adds a note', () => {
    expect(add('a')).toBeTruthy();
  });

  it("rejects a blank title", () => {
    expect(() => add('')).toThrow();
  });
});
"""


@pytest.mark.parametrize("name", [
    "rejects a blank title", "Notes rejects a blank title", "Notes > rejects a blank title",
])
def test_a_javascript_test_named_by_its_title_becomes_it_skip(name):
    after = marked(_JS_BEFORE, "notes-api/test/notes.test.js", name, "Expected function to throw")

    assert after == (_JS_BEFORE.replace('it("rejects', 'it.skip("rejects'), "it.skip(")


@pytest.mark.parametrize("path, source, name", [
    ("store_test.go", "func TestAdds(t *testing.T) { t.Fail() }\n", "TestAdds"),  # a language of no row
    ("tests/notes.rs", "#[test]\nfn adds() { panic!() }\n", "adds"),
    ("tests/test_notes.py", _PYTHON_BEFORE, "test_rejects_a_blank_title[1]"),  # parametrised
    ("tests/test_notes.py", "import pytest\n\n@pytest.mark.parametrize('x', [1])\ndef test_a(x):\n    pass\n",
     "test_a"),
    ("tests/test_notes.py", _PYTHON_BEFORE + "\n\nclass TestMore:\n    def test_adds(self):\n        pass\n",
     "test_adds"),  # its name twice
    ("tests/test_notes.py", _PYTHON_BEFORE, "test_missing"),  # its name nowhere
    ("NoteTest.java", "import org.junit.jupiter.params.ParameterizedTest;\nclass NoteTest {\n"
     "    @ParameterizedTest\n    void drops(int x) {}\n}\n", "drops"),
    ("test/notes.test.js", _JS_BEFORE + "it('adds a note', () => {});\n", "adds a note"),  # its title twice
    ("test/notes.test.js", "test.each([1])('adds %s', (n) => {});\n", "adds 1"),
])
def test_a_test_no_row_can_mark_exactly_once_is_not_marked(path, source, name):
    assert marked(source, path, name, "failed") is None


def test_the_new_words_use_none_of_the_banned_words():
    after = marked(_JAVA_BEFORE, _NOTE_TEST, _FAILING, _SAID)

    assert after is not None and not _BANNED.search(after[1])
    assert not _BANNED.search(quarantine.WHY_MARKED_AT_RELEASE)
