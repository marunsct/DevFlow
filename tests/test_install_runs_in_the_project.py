"""A bare `npm install` runs in the project instead of being refused.

One run spent two model calls on this: bare `npm install`, refused with
a message naming the directory to use, then the identical command with that
directory filled in. The refusal could only ever name one directory - a
project is pinned, and there is one - so the harness does what it was asking
for and says where it ran.
"""

import pytest

from app.tools.sandbox import (
    manifest_written_outside_the_project,
    the_project_this_command_belongs_in,
)


def _pinned(tmp_path, name="todo-app"):
    (tmp_path / name).mkdir()
    (tmp_path / name / "package.json").write_text("{}", encoding="utf-8")
    from app.tools.repository import _pin_project_directory

    _pin_project_directory(tmp_path, name)
    return tmp_path


@pytest.mark.parametrize("argv, project", [
    (["npm", "install"], "todo-app"),
    # Aimed with `--prefix` already, or writing no manifest: left alone.
    (["npm", "install", "--prefix", "todo-app"], None),
    (["npm", "test"], None),
])
def test_a_bare_install_is_aimed_at_the_pinned_project(tmp_path, argv, project):
    assert the_project_this_command_belongs_in(argv, str(_pinned(tmp_path))) == project


def test_nothing_to_redirect_to_when_no_project_is_pinned(tmp_path):
    assert the_project_this_command_belongs_in(["npm", "install"], str(tmp_path)) is None


def test_the_old_message_still_describes_the_same_commands(tmp_path):
    """The two must agree: the message exists for callers that only report."""
    root = _pinned(tmp_path)
    assert manifest_written_outside_the_project(["npm", "install"], str(root))
    assert manifest_written_outside_the_project(["npm", "test"], str(root)) is None


@pytest.mark.parametrize("chosen, ran_in, said", [
    (None, "todo-app", True),
    # A directory the model chose is not overridden.
    ("somewhere-else", "somewhere-else", False),
])
def test_the_run_is_redirected_and_says_so(tmp_path, monkeypatch, chosen, ran_in, said):
    from app.tools.sandbox import SandboxExecutor

    root = _pinned(tmp_path)
    seen = {}

    def fake_run(command, repo_root, role_name, category, extra_env, working_directory):
        seen["working_directory"] = working_directory
        return {"stdout": "", "stderr": "", "returncode": 0}

    monkeypatch.setattr(SandboxExecutor, "_run", staticmethod(fake_run))
    monkeypatch.setattr("app.tools.sandbox._record_execution", lambda *a, **k: None)
    monkeypatch.setattr("app.tools.sandbox._note_about_running_this_again", lambda *a, **k: "")

    outcome = SandboxExecutor.execute(["npm", "install"], str(root), category="install", working_directory=chosen)

    assert seen["working_directory"] == ran_in
    assert "error" not in outcome
    assert ("Ran this in" in (outcome.get("note") or "")) is said
