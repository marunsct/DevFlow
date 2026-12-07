"""`cd <dir> && ...` is dropped when <dir> is already the working directory.

Measured live on 2026-09-21, twice in one run, by two different roles::

    specialist_ui_ux_2   ["cd", "task-manager", "&&", "node", "--check", "app.js"]
                         working_directory: "task-manager"
    defect_fix_1_0       ["cd", "task-manager", "&&", "npx", "playwright", ...]
                         working_directory: "task-manager"

Both were refused with "`cd` is not a program. Pass `working_directory` to ..."
and both had already passed it, naming the directory the `cd` asks for. The
refusal is right about `cd` and useless about the situation: the agent did the
correct thing and belt-and-braced it, and paid a model call for the privilege.

Narrow on purpose. A `cd` to a *different* directory is a real disagreement
about where the command should run, and stays refused.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import strip_a_redundant_cd


@pytest.mark.parametrize("command, here, left", [
    pytest.param(["cd", "task-manager", "&&", "node", "--check", "app.js"], "task-manager",
                 ["node", "--check", "app.js"], id="the-exact-case-from-the-run"),
    pytest.param(["cd", "task-manager", "&&", "npx", "playwright", "test", "--reporter=line", "-g", "switching filters"],
                 "task-manager", ["npx", "playwright", "test", "--reporter=line", "-g", "switching filters"],
                 id="a-longer-command-keeps-all-its-arguments"),
    pytest.param(["cd", "task-manager/", "&&", "npm", "test"], "task-manager", ["npm", "test"], id="trailing-slash"),
    pytest.param(["cd", "/task-manager", "&&", "npm", "test"], "task-manager", ["npm", "test"], id="leading-slash"),
    pytest.param(["cd", "task-manager", "&&", "npm", "test"], "task-manager/", ["npm", "test"],
                 id="the-working-directory-spelled-with-a-slash"),
    pytest.param(["cd", ".", "&&", "npm", "test"], "task-manager", ["npm", "test"], id="cd-dot-wherever-it-is"),
])
def test_a_cd_to_the_working_directory_is_dropped_and_the_note_says_why(command, here, left):
    argv, note = strip_a_redundant_cd(command, here)

    assert argv == left
    assert "working_directory is already" in note
    assert "no shell here" in note


@pytest.mark.parametrize("command, here", [
    # A real disagreement about where to run; guessing would be clever, not safe.
    pytest.param(["cd", "other-project", "&&", "npm", "test"], "task-manager", id="a-cd-somewhere-else"),
    pytest.param(["cd", "task-manager", "&&", "npm", "test"], None, id="no-working-directory"),
    # Nothing to run after it, so there is nothing to rewrite to.
    pytest.param(["cd", "task-manager"], "task-manager", id="a-bare-cd"),
    pytest.param(["cd", "task-manager", "npm", "test"], "task-manager", id="a-cd-without-the-operator"),
    pytest.param(["npm", "test"], "task-manager", id="an-ordinary-command"),
    pytest.param([], "task-manager", id="an-empty-command"),
    # `list()` on a string splits it into characters, and the refusal downstream would then name a one-letter
    # executable instead of explaining that commands must be lists; the first version of this function did so.
    pytest.param("cd task-manager && npm test", "task-manager", id="a-string-command-is-handed-on-whole"),
])
def test_everything_else_is_left_alone(command, here):
    assert strip_a_redundant_cd(command, here) == (command, None)


def test_the_command_runs_without_its_cd_and_the_agent_is_told_why(tmp_path, monkeypatch):
    """After validation the command has already been refused."""
    from app.tools.sandbox import SandboxExecutor

    (tmp_path / "task-manager").mkdir()
    ran: list[list[str]] = []

    def the_container(cls, command, *args, **kwargs):
        ran.append(list(command))
        return {"returncode": "0", "stdout": "ok", "stderr": ""}

    monkeypatch.setattr(SandboxExecutor, "_run", classmethod(the_container))

    outcome = SandboxExecutor.execute(["cd", "task-manager", "&&", "node", "--check", "app.js"], str(tmp_path),
                                      "ui_ux_specialist", working_directory="task-manager")

    assert ran == [["node", "--check", "app.js"]]
    assert "task-manager" in outcome["note"]
