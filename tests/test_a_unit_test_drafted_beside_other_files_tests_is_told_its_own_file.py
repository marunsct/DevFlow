"""A unit test drafted beside the tests of the other files of its work is told which file is its own.

Measured on one tasks API run: the harness's testing work order held `test___init__.py`, `test_main.py`,
`test_database.py`, `test_auth.py` and `test_models.py`; each draft was shown all the product's code and the whole
specification, and `test_auth.py` was drafted as the route tests (signup, signin, items) beside `test_main.py` and a
third copy in `test___init__.py`, testing none of `auth.py`'s own functions. Over 208 stored Python workspaces, seven
held two test files sharing at least five and half their test names.
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.graph import drafting

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CODE = ["tasks-api/tasks_api/auth.py", "tasks-api/tasks_api/main.py", "tasks-api/tasks_api/database.py"]


def _a_written_product(tmp_path):
    (tmp_path / "tasks-api/tasks_api").mkdir(parents=True)
    for path in CODE:
        (tmp_path / path).write_text("def f():\n    return 1\n")
    return tmp_path


def _order(*tests):
    return SimpleNamespace(task_description="Write the automated tests that prove the other work orders.",
                           files=list(tests), acceptance_criteria=[], interfaces=[])


def _what_the_draft_of(path, tmp_path, order):
    return " ".join(drafting.draft_request(_a_written_product(tmp_path), path, order, None, None,
                                           code_under_test=CODE).split())


def test_a_unit_test_beside_the_other_files_tests_is_told_its_own_file_and_theirs(tmp_path):
    order = _order("tasks-api/tests/test_auth.py", "tasks-api/tests/test_main.py", "tasks-api/tests/test_database.py")

    told = _what_the_draft_of("tasks-api/tests/test_auth.py", tmp_path, order)

    assert "This file is the unit test of `tasks-api/tasks_api/auth.py`" in told
    assert "`tasks-api/tests/test_main.py`, `tasks-api/tests/test_database.py`" in told
    assert "tested in that file's test, not here" in told


def test_a_unit_test_that_is_its_work_s_only_test_is_told_nothing_of_the_kind(tmp_path):
    told = _what_the_draft_of("tasks-api/tests/test_auth.py", tmp_path, _order("tasks-api/tests/test_auth.py"))

    assert "This file is the unit test of" not in told


def test_a_test_named_for_no_one_file_is_told_nothing_of_the_kind(tmp_path):
    order = _order("tasks-api/tests/test_api.py", "tasks-api/tests/test_main.py")

    told = _what_the_draft_of("tasks-api/tests/test_api.py", tmp_path, order)

    assert "This file is the unit test of" not in told


@pytest.mark.parametrize("test, code", [
    ("tasks-api/tests/test___init__.py", "tasks-api/tasks_api/__init__.py"),
    ("notes/tests/store.test.ts", "notes/src/store.ts"),
    ("notes/tests/store.spec.js", "notes/src/store.js"),
    ("notes/store_test.go", "notes/store.go"),
    ("notes/src/test/java/app/NoteServiceTest.java", "notes/src/main/java/app/NoteService.java"),
    ("notes/spec/note_spec.rb", "notes/lib/note.rb"),
    ("notes/tests/UnitTests/NoteStoreTests.cs", "notes/src/App/NoteStore.cs"),
])
def test_a_unit_test_is_named_for_its_file_in_each_language_s_convention(test, code):
    others = ["notes/src/other.ts", "notes/lib/other.rb", "tasks-api/tasks_api/main.py"]

    assert drafting.the_code_a_test_is_named_for(test, [code, *others]) == code


def test_the_rule_uses_none_of_the_banned_words():
    assert not BANNED.search(drafting.ITS_OWN_FILE)
