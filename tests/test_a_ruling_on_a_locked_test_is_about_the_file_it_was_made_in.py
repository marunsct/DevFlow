"""A ruling on a locked test does not cover a right test of the same title in another file (LF.2576).

Found in a review of the code: a test ruled wrong in one file also exempted "returns 404 for an unknown id" in another.
Its defect went to no fixer, and a fix that broke it was kept. A ruling stored before files were kept works as it did.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from a_locked_suite import locked, measured

from app.acceptance import junit, suite
from app.graph import locked_test_judged_first as judged_first
from app.graph import ruled_wrong

TITLE = "test_ac1_unknown_id_answers_404"
FILES = {"test_notes.py": f"def {TITLE}():\n    assert get('/notes/9') == 404\n",
         "test_tags.py": f"def {TITLE}():\n    assert get('/tags/9') == 404\n"}
NOTES, TAGS = f"acceptance: acceptance.test_notes › {TITLE}", f"acceptance: acceptance.test_tags › {TITLE}"


def _fails_in(root, file, other="passed"):
    """The suite measured with the test failing in `file`; `other` is how its namesake did."""
    twin = next(name for name in FILES if name != file)
    suite._keep_the_result(root, suite._judged(root, suite.AcceptanceResult(ran=True, report=junit.Report(
        found=True, tests=[junit.TestResult(name=TITLE, suite=f"acceptance.{file[:-3]}", outcome="failed", message="200"),
                           junit.TestResult(name=TITLE, suite=f"acceptance.{twin[:-3]}", outcome=other)])), False))


@pytest.fixture
def ruled(tmp_path):
    """The test of `test_notes.py` ruled wrong, staying locked."""
    locked(tmp_path, FILES, {TITLE: "failed"})
    _fails_in(tmp_path, "test_notes.py")
    suite.record_judged_unpassable(tmp_path, {"AC-1": [TITLE]})
    suite.defer(tmp_path, {"AC-1": f"{suite.JUDGED_A_FAULTY_TEST}: `{TITLE}`"})
    return tmp_path


def test_a_fix_that_breaks_the_test_of_the_other_file_has_broken_something(ruled):
    assert ruled_wrong.still_counted(ruled, [NOTES, TAGS]) == [TAGS]


def test_a_defect_of_the_other_file_s_test_goes_to_a_fixer(ruled):
    assert ruled_wrong.only_such_tests_fail(ruled, ["AC-1"])

    _fails_in(ruled, "test_tags.py")

    assert not ruled_wrong.only_such_tests_fail(ruled, ["AC-1"])


def test_a_ruling_stored_without_a_file_covers_its_title_as_before(ruled):
    path = ruled / suite.STATE_FILE
    state = json.loads(path.read_text())
    state.pop("judged_unpassable_files", None)
    path.write_text(json.dumps(state))

    assert ruled_wrong.still_counted(ruled, [NOTES, TAGS]) == []


def _judged(root, name, wrong=False):
    judged_first._awaiting(root, [name], {name: ["a blocker names it"]}, [])
    judged_first.rule(root, [TITLE], [f"`{TITLE}` cannot pass"] if wrong else [], SimpleNamespace(rulings=[]))


def test_a_judge_s_ruling_is_found_for_the_file_it_was_made_in_alone(tmp_path):
    locked(tmp_path, FILES, {TITLE: "passed"})

    _judged(tmp_path, NOTES)

    assert judged_first.ruling_on(tmp_path, NOTES)["supports"] == "the locked test"
    assert judged_first.ruling_on(tmp_path, TAGS) is None

    _judged(tmp_path, TAGS, wrong=True)

    assert judged_first.ruling_on(tmp_path, TAGS)["supports"] == "the other side"
    assert judged_first.ruling_on(tmp_path, NOTES)["supports"] == "the locked test"


def test_a_judge_s_ruling_stored_without_a_file_is_found_for_both(tmp_path):
    locked(tmp_path, FILES, {TITLE: "passed"})
    (tmp_path / judged_first.RULINGS).write_text(json.dumps({"rulings": {TITLE: {"supports": "the locked test"}}}))

    assert judged_first.ruling_on(tmp_path, NOTES) and judged_first.ruling_on(tmp_path, TAGS)


def test_a_title_one_file_holds_keeps_its_ruling_when_that_file_is_renamed(tmp_path):
    folder = locked(tmp_path, {"test_notes.py": FILES["test_notes.py"]}, {TITLE: "failed"})
    _judged(tmp_path, TITLE)

    (folder / "test_notes.py").rename(folder / "test_s01_notes.py")
    measured(tmp_path, {TITLE: "failed"})

    assert judged_first.ruling_on(tmp_path, TITLE)
