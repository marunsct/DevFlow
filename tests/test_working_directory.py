"""A command must be able to run inside the project without a shell.

There is no shell in the sandbox, so an agent cannot `cd`. Before
`working_directory` existed, the only way to aim a command at a subdirectory
was a flag the tool happened to provide: `npm --prefix` has one, `npx` and a
shell script have nothing.

Measured on one run, the specialists spent eight commands discovering
`--prefix`, and these were refused outright with no alternative:

    ["cd", "todo-app", "&&", "npx", "jest"]              x2
    ["cd", "todo-app", "&&", "npm", "ci"]
    ["cd", "todo-app", "&&", "./scripts/line_count_check.sh"]
    ["bash", "-lc", "cd todo-app && ./scripts/line_count_check.sh"]

Allowlisting `cd` or `bash` would hand back the shell the sandbox exists to
withhold. This parameter is the alternative.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import (
    WorkingDirectoryRejected,
    resolve_working_directory,
    workspace_rooted_arguments,
)


@pytest.mark.parametrize(("given", "resolved"), [
    (None, ""),
    ("", ""),
    ("todo-app", "todo-app"),
    # Agents read the absolute path out of tool results and pass it back.
    ("{workspace}/todo-app", "todo-app"),
    # `/project` is how every other tool here is addressed. Measured on one run: the UI specialist ran its
    # verifier with `working_directory="/todo-app"` and was told it was "outside the workspace".
    ("/todo-app", "todo-app"),
    # Measured on one run: the defect-fix agent passed `/`, was refused, and spent two more gates on `pwd` and `ls`.
    ("/", ""),
], ids=["none", "empty", "relative", "the-workspace-s-own-absolute-path", "workspace-rooted", "the-bare-root"])
def test_a_working_directory_resolves_inside_the_workspace(tmp_path, given, resolved):
    (tmp_path / "todo-app").mkdir()
    given = given if given is None else given.format(workspace=tmp_path)

    assert resolve_working_directory(str(tmp_path), given) == str((tmp_path / resolved).resolve())


@pytest.mark.parametrize("refused", ["..", "../..", "/etc", "todo-app/../..", "/../..", "nope"])
def test_a_path_outside_the_workspace_or_missing_is_refused(tmp_path, refused):
    """Reading the slash as workspace-relative must not become a way out."""
    (tmp_path / "todo-app").mkdir()

    with pytest.raises(WorkingDirectoryRejected):
        resolve_working_directory(str(tmp_path), refused)


def test_a_file_is_not_a_working_directory(tmp_path):
    (tmp_path / "package.json").write_text("{}")

    with pytest.raises(WorkingDirectoryRejected) as exc:
        resolve_working_directory(str(tmp_path), "package.json")

    assert "not a directory" in str(exc.value)


def _validation_runs_in(tmp_path, monkeypatch):
    from app.tools import repository

    seen = {}

    class _Executor:
        @staticmethod
        def execute(**kwargs):
            seen.update(kwargs)
            return {"returncode": "0", "stdout": "", "stderr": ""}

    monkeypatch.setattr("app.tools.sandbox.SandboxExecutor", _Executor)
    repository.run_approved_validation(str(tmp_path), ["npm", "test"])
    return seen["working_directory"]


def test_validation_runs_in_the_pinned_project_by_default(tmp_path, monkeypatch):
    """`npm test` at the workspace root ran npm's `exit 1` placeholder.

    The pin already decides where code is written. A test command that ignored
    it reported a failure that had nothing to do with the tests.
    """
    (tmp_path / "todo-app").mkdir()
    (tmp_path / ".project-directory").write_text("todo-app")

    assert _validation_runs_in(tmp_path, monkeypatch) == "todo-app"


def test_validation_without_a_pin_runs_at_the_root(tmp_path, monkeypatch):
    assert _validation_runs_in(tmp_path, monkeypatch) is None


def test_a_manifest_command_aimed_at_the_project_is_allowed(tmp_path, monkeypatch):
    """A root manifest is avoided by running in the project, aimed or not.

    This used to refuse the un-aimed command and name the directory to use.
    It now runs it there, because the refusal could only ever name the one
    pinned project and the model's next call was always the same command with
    that directory filled in. Both forms must end up running in `todo-app`.
    """
    from app.tools.sandbox import SandboxExecutor

    (tmp_path / "todo-app").mkdir()
    (tmp_path / ".project-directory").write_text("todo-app")

    ran = {}

    def _fake_run(cls, command, repo_root, role_name, category, extra_env, working_directory):
        ran["ok"] = True
        ran["working_directory"] = working_directory
        return {"returncode": "0", "stdout": "", "stderr": ""}

    monkeypatch.setattr(SandboxExecutor, "_run", classmethod(_fake_run))

    redirected = SandboxExecutor.execute(
        ["npm", "init", "-y"], str(tmp_path), "testing_specialist"
    )
    assert "error" not in redirected
    assert ran["working_directory"] == "todo-app"
    assert "workspace root" in redirected["note"]

    ran.clear()
    SandboxExecutor.execute(
        ["npm", "init", "-y"], str(tmp_path), "testing_specialist", working_directory="todo-app"
    )
    assert ran.get("ok") is True
    assert ran["working_directory"] == "todo-app"


def test_the_backend_specialist_can_run_node():
    """It was refused `node -e ...` on code it had just written, while `npx` was allowed."""
    from app.tools.sandbox import allowed_executables

    assert "node" in allowed_executables("backend_specialist")


# --- the same convention, in command arguments ----------------------------


@pytest.mark.parametrize(("directories", "files", "argv", "runs_in", "sent"), [
    # Measured on one run: `wc -l /simple-to-do-list-app/index.html` found nothing, and the documentation
    # specialist spent six approval gates on `pwd`, `ls /`, `find` and two more spellings of the same command.
    (["proj"], ["proj/index.html"], ["wc", "-l", "/proj/index.html"], "", ["wc", "-l", "proj/index.html"]),
    # The workspace is mounted at /workspace in a sandbox container and used in place otherwise; a path relative
    # to where the command runs is right in both.
    (["proj"], ["proj/index.html"], ["wc", "-l", "/proj/index.html"], "proj", ["wc", "-l", "index.html"]),
    # A `mkdir` target does not exist yet by definition. Measured on one run: the testing specialist spent five
    # gates on `mkdir -p /simple-to-do-list-app/tests` and left the tests in the wrong directory.
    (["proj"], [], ["mkdir", "-p", "/proj/tests"], "", ["mkdir", "-p", "proj/tests"]),
    ([], [], ["mkdir", "-p", "/tests"], "", ["mkdir", "-p", "tests"]),
], ids=["a-file", "relative-to-where-it-runs", "a-directory-being-created", "a-new-directory-at-the-root"])
def test_a_workspace_rooted_argument_names_the_file_it_means(tmp_path, directories, files, argv, runs_in, sent):
    for directory in directories:
        (tmp_path / directory).mkdir(parents=True)
    for relative in files:
        (tmp_path / relative).write_text("x", encoding="utf-8")

    assert workspace_rooted_arguments(argv, str(tmp_path), str(tmp_path / runs_in)) == sent


@pytest.mark.parametrize(("present", "argv"), [
    ([], ["node", "/usr"]),
    ([], ["cat", "/etc/passwd"]),
    # A regex, a URL or a flag has no workspace file behind it, so nothing fires.
    ([], ["grep", "/nothing-here/", "-r"]),
    # argv[0] goes through the allowlist by basename; rewriting it would change which program was approved.
    (["node"], ["/node", "x"]),
    # `/../secret` must not become a way to name a file the sandbox hides.
    (["../secret.txt"], ["wc", "-l", "/../secret.txt"]),
    # Accepting a missing path must not widen the rule to everything absolute.
    ([], ["mkdir", "-p", "/nothing/here/deep"]),
], ids=["a-system-path", "a-system-file", "not-a-path", "the-executable", "outside-the-workspace", "no-parent-here"])
def test_any_other_argument_is_left_alone(tmp_path, present, argv):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    for relative in present:
        (workspace / relative).write_text("s", encoding="utf-8")

    assert workspace_rooted_arguments(argv, str(workspace), str(workspace)) == argv
