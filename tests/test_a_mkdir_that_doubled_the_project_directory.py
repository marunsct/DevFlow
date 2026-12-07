"""A command that creates a path repeating its working directory has the repeat dropped.

`strip_a_doubled_working_directory` rewrites only when the path as given does not exist and the stripped one does, so a
project that really holds a directory of its own name resolves as written. A command that *creates* the path fits
neither case and succeeds, so no failure or hint ever follows it. Measured on one run: `mkdir -p task-manager/e2e` with
working directory `task-manager` made `task-manager/task-manager/e2e`, a stray empty directory shipped in the workspace,
and later `ls` calls were answered with a hint pointing at the doubled path.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import strip_a_doubled_working_directory


@pytest.fixture
def a_project(tmp_path):
    (tmp_path / "task-manager").mkdir()
    return tmp_path


@pytest.mark.parametrize("project, command, expected", [
    ("task-manager", ["mkdir", "-p", "task-manager/e2e"], ["mkdir", "-p", "e2e"]),
    ("task-manager", ["mkdir", "-p", "./task-manager/e2e"], ["mkdir", "-p", "e2e"]),
    ("task-manager", ["mkdir", "-p", "/task-manager/e2e"], ["mkdir", "-p", "e2e"]),
    ("task-manager", ["install", "-d", "task-manager/e2e"], ["install", "-d", "e2e"]),
    ("task-manager", ["mkdir", "-p", "task-manager/tests/e2e/fixtures"], ["mkdir", "-p", "tests/e2e/fixtures"]),
    ("todo-app", ["mkdir", "-p", "todo-app/e2e"], ["mkdir", "-p", "e2e"]),
    ("my_service", ["mkdir", "-p", "my_service/migrations"], ["mkdir", "-p", "migrations"]),
    ("backend", ["mkdir", "-p", "backend/internal/store"], ["mkdir", "-p", "internal/store"]),
    ("crate-name", ["mkdir", "-p", "crate-name/benches"], ["mkdir", "-p", "benches"]),
])
def test_a_command_that_creates_a_doubled_path_has_the_repeat_dropped(tmp_path, project, command, expected):
    (tmp_path / project).mkdir()

    assert strip_a_doubled_working_directory(command, str(tmp_path), project)[0] == expected


def test_the_note_says_the_command_creates_the_path_and_names_the_working_directory(a_project):
    _, note = strip_a_doubled_working_directory(["mkdir", "-p", "task-manager/e2e"], str(a_project), "task-manager")

    assert "this command creates the path" in note
    assert "task-manager/task-manager/" in note
    assert "the working directory is already 'task-manager'" in note


def test_a_path_given_absent_and_present_shortened_is_still_rewritten(a_project):
    (a_project / "task-manager" / "app.test.mjs").write_text("x")

    command, note = strip_a_doubled_working_directory(
        ["node", "--test", "task-manager/app.test.mjs"], str(a_project), "task-manager")

    assert command == ["node", "--test", "app.test.mjs"]
    assert "the shortened one does" in note


@pytest.mark.parametrize("command, working_directory", [
    (["node", "--test", "task-manager/app.test.mjs"], "task-manager"),  # reads; neither path exists: no guess
    (["mkdir", "-p", "src/components"], "task-manager"),
    (["mkdir", "-p", "task-manager/e2e"], None),
    ("mkdir -p task-manager/e2e", "task-manager"),  # a string is refused downstream with its own message
], ids=["a-read-neither-path-exists", "no-repeat", "no-working-directory", "a-string-command"])
def test_a_command_with_nothing_to_strip_is_left_alone(a_project, command, working_directory):
    assert strip_a_doubled_working_directory(command, str(a_project), working_directory) == (command, None)


def test_a_genuine_directory_of_the_same_name_is_respected(a_project):
    (a_project / "task-manager" / "task-manager").mkdir()
    command = ["mkdir", "-p", "task-manager/e2e"]

    assert strip_a_doubled_working_directory(command, str(a_project), "task-manager") == (command, None)
