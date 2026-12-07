"""A command that cannot find a file must be told where the file is.

Measured live on one run's UI stage: five calls in 36 seconds ran `node --test main.test.js` with no working
directory and each answered `Could not find 'main.test.js'`; the repeat note told the agent to change the command or
the file, both wrong - the file was in the project directory, which one call had already used. The note is read off
the command's own arguments rather than the runner's error text, so no runner is special.
"""

from __future__ import annotations

import pytest

from app.tools import sandbox
from app.tools.sandbox import _where_the_files_it_named_actually_are


@pytest.fixture
def a_workspace(tmp_path):
    """One run's shape: tests inside a project directory, one level down; beside it dependencies, runner output and
    a script, none of which is ever the answer."""
    project = tmp_path / "simple-to-do-list-app"
    project.mkdir()
    (project / "main.test.js").write_text("// tests\n")
    (project / "storage.test.js").write_text("// tests\n")
    (project / "main.js").write_text("export const x = 1;\n")
    (tmp_path / "node_modules" / "some-package").mkdir(parents=True)
    (tmp_path / "node_modules" / "some-package" / "index.test.js").write_text("// theirs\n")
    (tmp_path / "test-results").mkdir()
    (tmp_path / "test-results" / "report.test.js").write_text("// a copy\n")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "build.sh").write_text("#!/bin/sh\n")
    return tmp_path


@pytest.mark.parametrize("command", [
    ["node", "--test", "main.test.js"],
    ["pytest", "main.test.js"],
    ["go", "test", "main.test.js"],
    ["ruby", "main.test.js"],
    ["deno", "test", "main.test.js"],
])
def test_the_note_names_where_the_file_is_and_the_working_directory_to_set(a_workspace, command):
    note = _where_the_files_it_named_actually_are(str(a_workspace), command, None)

    assert "simple-to-do-list-app/main.test.js" in note
    assert "working_directory" in note


def test_every_missing_file_is_named_not_only_the_first(a_workspace):
    note = _where_the_files_it_named_actually_are(
        str(a_workspace), ["node", "--test", "main.test.js", "storage.test.js"], None)

    assert "simple-to-do-list-app/main.test.js" in note and "simple-to-do-list-app/storage.test.js" in note


@pytest.mark.parametrize("command, working_directory", [
    pytest.param(["node", "--test", "main.test.js"], "simple-to-do-list-app", id="the file is where it ran"),
    pytest.param(["npm", "test"], None, id="no file named"),
    pytest.param(["npm", "test", "--reporter=line", "-v"], None, id="a flag is not a path"),
    pytest.param(["node", "--test", "nothing-wrote-this.js"], None, id="the file is nowhere"),
    pytest.param(["build.sh"], None, id="the executable is not searched for"),
    pytest.param(["node", "--test", "index.test.js"], None, id="dependencies are not the answer"),
    pytest.param(["node", "--test", "report.test.js"], None, id="runner output is not the answer"),
])
def test_the_note_says_nothing_when_it_cannot_name_somewhere_real(a_workspace, command, working_directory):
    assert _where_the_files_it_named_actually_are(str(a_workspace), command, working_directory) == ""


def test_an_unreadable_workspace_says_nothing_rather_than_raising():
    """This runs while a command is already failing."""
    assert _where_the_files_it_named_actually_are("/definitely/not/a/directory", ["node", "--test", "x.js"], None) == ""


def test_the_number_of_places_named_is_capped_at_three(tmp_path):
    for index in range(7):
        (tmp_path / f"copy{index}").mkdir()
        (tmp_path / f"copy{index}" / "app.test.js").write_text("// one of many\n")

    note = _where_the_files_it_named_actually_are(str(tmp_path), ["node", "--test", "app.test.js"], None)

    assert note.count("/app.test.js") == 3, note


@pytest.mark.parametrize("answered, named", [
    ({"stdout": "", "stderr": "Could not find 'main.test.js'\n", "returncode": "1"}, True),
    ({"stdout": "ok", "stderr": "", "returncode": "0"}, False),
])
def test_a_failed_command_carries_the_note_at_its_first_failure_and_a_passing_one_does_not(
        a_workspace, monkeypatch, answered, named):
    monkeypatch.setattr(sandbox, "execution_enabled", lambda: True)
    monkeypatch.setattr(sandbox.SandboxExecutor, "_run", staticmethod(lambda *args, **kwargs: dict(answered)))

    result = sandbox.SandboxExecutor.execute(
        ["node", "--test", "main.test.js"], str(a_workspace), role_name="testing", category="test")

    assert ("simple-to-do-list-app/main.test.js" in result.get("note", "")) is named
