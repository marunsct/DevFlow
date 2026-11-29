"""The files a diagnosis of a recurring cause names are the files its rewrite takes first (LF.1744).

Measured on a service that did not start: after two failed fixes the diagnosis said the two classes of one bean name
clash were the cause and named their files; the five whole-file rewrites after it were each given the unit test and
the entry point the failure text named, three were reverted for the same compiler line, and the sprint was planned
again. The diagnosis's text was also cut at 600 characters inside its file list ("Files: notes-api/src/ma").
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

import the_fix_stage

from app.graph import cause_journal
from app.graph.rewritten_fixes import files_to_fix

JAVA = "notes-api/src/main/java/app/notes_api"
CLASHING = [f"{JAVA}/HealthController.java", f"{JAVA}/controller/HealthController.java"]
LONG = "The application crashes at startup because Spring scans two classes named HealthController. " * 8


class _Diagnoser:
    """The diagnosis model, at the edge: answers one object naming the two clashing classes' files."""

    def __init__(self, hypothesis=LONG):
        self.hypothesis = hypothesis

    def invoke(self, messages, **kwargs):
        return SimpleNamespace(content='{"files": ["%s", "%s"], "symbols": ["HealthController"], "hypothesis": "%s"}'
                                       % (*CLASHING, self.hypothesis))


def _project(tmp_path):
    for name in (*CLASHING, f"{JAVA}/Application.java", "notes-api/src/test/java/app/notes_api/NoteControllerTest.java"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("class HealthController {}\n")
    return tmp_path


def _the_start_defect():
    return the_fix_stage.a_defect("The product does not start for the acceptance suite, so no test can reach it.",
                                  kind="failing_test", evidence=[{"test": "starts"}], cause_key="start:the product",
                                  affected_files=[])


def _failed_twice(root, defect):
    for n in (1, 2):
        cause_journal.record(root, defect, {"stage": f"defect_fix_{n}_0",
                                            "files": ["notes-api/src/test/java/app/notes_api/NoteControllerTest.java"],
                                            "did": "Changed the mock import", "outcome": "reverted: it broke 1 test"})


@pytest.fixture
def diagnosed(tmp_path, monkeypatch):
    monkeypatch.setenv("DIAGNOSE_A_RECURRING_CAUSE", "on")
    root, defect = _project(tmp_path), _the_start_defect()
    _failed_twice(root, defect)
    said = cause_journal.diagnosed(root, defect, "Application run failed", _Diagnoser())
    return root, defect, said


def test_the_rewrite_after_a_diagnosis_takes_the_files_it_names_first(diagnosed):
    root, defect, _ = diagnosed
    failure = ("at app.notes_api.Application.main(Application.java:13)\n"
               "notes-api/src/test/java/app/notes_api/NoteControllerTest.java line 25: package does not exist")
    defect.affected_files = []
    defect.actual_behavior = failure

    found = files_to_fix(defect, failure, root, lambda _: True)

    assert found[:2] == CLASHING
    assert f"{JAVA}/Application.java" in found, "what the failure names still follows"


def test_a_diagnosis_cut_to_its_length_keeps_its_files_whole(diagnosed):
    _, _, said = diagnosed

    assert len(said) <= 600
    assert said.endswith(f"Files: {CLASHING[0]}, {CLASHING[1]}.")


def test_a_diagnosed_file_the_rewrite_may_not_write_is_left_out(diagnosed):
    root, defect, _ = diagnosed

    found = files_to_fix(defect, "no file named here", root, lambda path: path != CLASHING[0])

    assert found == [CLASHING[1]]


def test_a_cause_never_diagnosed_takes_its_files_as_before(tmp_path):
    root = _project(tmp_path)
    defect = _the_start_defect()
    failure = "at app.notes_api.Application.main(Application.java:13)"

    assert files_to_fix(defect, failure, root, lambda _: True) == [f"{JAVA}/Application.java"]
