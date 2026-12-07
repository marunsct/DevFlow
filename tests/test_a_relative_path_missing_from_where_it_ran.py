"""A relative path reported missing is placed: where it was looked for, and where it is.

One run's `specialist_ui_ux_0` wrote `todo-list/validate.mjs` reading
`./style.css`, and ran it from the workspace root, then from `todo-list` with
the script still named from the root, then flipped the path between
`./style.css` and `todo-list/style.css` four times. ENOENT every time, about a
dozen calls, and no result named the directory the path was looked for in.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.tools.sandbox import _a_relative_path_missing_from_where_it_ran as note

NODE_ENOENT = (
    "node:fs:448\n    return binding.readFileUtf8(path, stringToFlags(options.flag));\n\n"
    "Error: ENOENT: no such file or directory, open './style.css'\n"
    "    at readFileSync (node:fs:448:20)\n  code: 'ENOENT',\n  path: './style.css'\n}\n"
)


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "todo-list").mkdir()
    (tmp_path / "todo-list" / "style.css").write_text("body{}\n")
    (tmp_path / "todo-list" / "validate.mjs").write_text("x\n")
    return tmp_path


def test_the_measured_case_names_where_it_ran_and_where_the_file_is(workspace):
    message = note({"stderr": NODE_ENOENT, "returncode": "1"}, workspace, None)

    assert "the workspace root" in message
    assert "It is at 'todo-list/style.css'" in message
    assert "Run with working_directory 'todo-list'" in message
    assert "resolves from the working directory, not from the file that names it" in message


def test_a_path_doubled_by_the_working_directory(workspace):
    stderr = "Error: ENOENT: no such file or directory, open 'todo-list/style.css'\n"

    message = note({"stderr": stderr}, workspace, "todo-list")

    assert "'todo-list'" in message
    assert "It is at 'todo-list/style.css'" in message
    assert "Run with no working_directory" in message


@pytest.mark.parametrize("stderr, where", [
    pytest.param("Error: Cannot find module 'validate.mjs'\n    at Module._resolveFilename\n", "todo-list/validate.mjs",
                 id="a-script-named-from-the-wrong-place"),
    pytest.param("FileNotFoundError: [Errno 2] No such file or directory: 'style.css'\n", "todo-list/style.css",
                 id="python"),
    pytest.param("cat: style.css: No such file or directory\n", "todo-list/style.css", id="the-shell"),
])
def test_each_runtime_s_missing_file_is_placed(workspace, stderr, where):
    assert f"It is at '{where}'" in note({"stderr": stderr}, workspace, None)


@pytest.mark.parametrize("stderr, here", [
    # Then something else is wrong, and this would mislead.
    pytest.param(NODE_ENOENT, "todo-list", id="a-file-that-is-where-it-was-looked-for"),
    pytest.param("Error: ENOENT: no such file or directory, open './missing.css'\n", None,
                 id="a-file-that-exists-nowhere"),
    pytest.param("Error: Cannot find module 'express'\n", None, id="a-package-is-not-a-path"),
    pytest.param("", None, id="nothing-printed"),
])
def test_it_stays_quiet(workspace, stderr, here):
    assert note({"stdout": "", "stderr": stderr}, workspace, here) == ""


def test_it_stays_quiet_on_two_candidates(workspace):
    (workspace / "other").mkdir()
    (workspace / "other" / "style.css").write_text("x\n")

    assert note({"stderr": NODE_ENOENT}, workspace, None) == ""


def test_a_dependency_directory_is_not_offered(workspace):
    hidden = workspace / "todo-list" / "node_modules" / "pkg"
    hidden.mkdir(parents=True)
    (hidden / "theme.css").write_text("x\n")
    stderr = "Error: ENOENT: no such file or directory, open 'theme.css'\n"

    assert note({"stderr": stderr}, workspace, None) == ""


def test_it_is_attached_to_a_command_s_result(workspace, monkeypatch):
    """Defined and called: a note nothing calls helps nobody."""
    from app.tools.sandbox import SandboxExecutor

    monkeypatch.setattr(SandboxExecutor, "_run", classmethod(
        lambda cls, *a, **k: {"returncode": "1", "stdout": "", "stderr": NODE_ENOENT}))

    outcome = SandboxExecutor.execute(["node", "todo-list/validate.mjs"], str(workspace), "ui_ux_specialist")

    assert "It is at 'todo-list/style.css'" in str(outcome)
