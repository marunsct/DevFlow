"""Code passed on the command line runs from a recorded throwaway file (owner's decision, 2026-10-20).

`python -c` and `node -e` were refused ("it can execute arbitrary code. Put the
code in a file ... named `tmp-<what it checks>`"); measured, 10 such refusals on
one run, 35 on another, each a model call - and the advice was rarely followed.
The harness now does what the advice says: the snippet is saved as a `tmp-`
file in the project, where it is readable afterwards and swept before the next
test round and at release, and that file is run.

The stack note says so too (deep review 2026-11-25, item 6): over 10 runs, 526 requests said such code "is refused
every time"; of 209 inline commands sent anyway, 207 ran from a `tmp-inline-*` file, and the models that obeyed wrote,
ran and deleted 28 scratch files of their own - about 70 extra calls.
"""
from __future__ import annotations

import re
import shutil
from types import SimpleNamespace

import pytest

from app.agents.specialists import describe_stack
from app.analysis.file_kinds import is_scratch
from app.tools.agent_toolkit import _code_on_the_command_line_as_a_file, build_terminal_command_tool

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture
def ran(monkeypatch):
    calls = []
    from app.tools.sandbox import SandboxExecutor

    monkeypatch.setattr(SandboxExecutor, "execute", staticmethod(
        lambda **kw: calls.append((kw["command"], kw.get("working_directory"))) or {"returncode": "0"}))
    return calls


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / ".project-directory").write_text("shop\n")
    (tmp_path / "shop").mkdir()
    return tmp_path


def _run(workspace, argv, working_directory=None):
    tool = build_terminal_command_tool(str(workspace), "backend")
    return tool.func(command=argv, working_directory=working_directory)


def test_python_code_runs_from_a_file_in_the_project(workspace, ran):
    result = _run(workspace, ["task-management/.venv/bin/python", "-c", "import sys; print(sys.argv)", "a", "b"])

    [(argv, where)] = ran
    assert where is None
    assert argv[0] == "task-management/.venv/bin/python" and argv[2:] == ["a", "b"]
    assert argv[1].startswith("shop/tmp-") and argv[1].endswith(".py") and is_scratch(argv[1])
    assert (workspace / argv[1]).read_text() == "import sys; print(sys.argv)\n"
    assert argv[1] in result["note"] and not BANNED.search(result["note"])


def test_node_code_runs_from_a_file_in_the_working_directory(workspace, ran):
    _run(workspace, ["node", "-e", "console.log(require('fs').existsSync('package.json'))"], working_directory="shop")

    [(argv, where)] = ran
    assert where == "shop" and argv[0] == "node" and len(argv) == 2
    assert argv[1].startswith("tmp-") and argv[1].endswith(".cjs")
    assert "existsSync" in (workspace / "shop" / argv[1]).read_text()


def test_a_printed_expression_is_printed(workspace, ran):
    _run(workspace, ["node", "-p", "1 + 1"], working_directory="shop")

    [(argv, _where)] = ran
    assert "console.log" in (workspace / "shop" / argv[1]).read_text()


def test_other_commands_run_as_they_are(workspace, ran):
    _run(workspace, ["npm", "test"], working_directory="shop")

    assert ran == [(["npm", "test"], "shop")]


def test_the_saved_file_is_swept_before_the_next_test_round(workspace, ran):
    """Measured on one gate run: seven `tmp-inline-` files sat in the product. The
    sweep removes only a file the project memory says a stage wrote, and these
    were written by the command itself."""
    from app.tools.repository import clear_the_throwaways_left_behind

    _run(workspace, ["python3", "-c", "print(1)"])
    [(argv, _)] = ran
    assert (workspace / argv[1]).exists()

    assert clear_the_throwaways_left_behind(workspace) == [argv[1]]
    assert not (workspace / argv[1]).exists()


def test_the_tool_says_what_it_does_with_code_on_the_command_line_in_every_language_it_rewrites(workspace):
    """It said such code was refused and to write, run and delete a file - three
    calls for what one now does."""
    description = build_terminal_command_tool(str(workspace), "backend").description

    assert "are refused" not in description and "tmp-inline-" in description
    assert not BANNED.search(description[description.index("Code passed"):description.index("the harness removes the file")])
    for named in ("`python -c`", "`node -e`", "`ruby -e`", "`php -r`"):
        assert named in description
    assert "{code_flags}" not in description


@pytest.mark.skipif(not (shutil.which("python") or shutil.which("python3")), reason="no Python on PATH to name")
def test_the_stack_note_says_the_code_runs_from_a_saved_file(tmp_path):
    stack = SimpleNamespace(language="Python", framework="FastAPI", frontend_framework="React on Vite",
                            database="PostgreSQL", testing_framework="pytest", additional_tools=())
    described = describe_stack(stack, str(tmp_path))
    note = described[described.index("Code passed to a program"):]
    note = note[:note.index("\n")]

    assert "refused" not in note
    assert "`tmp-inline-*`" in note and "removes" in note
    assert "python -c" in note
    assert not BANNED.search(note)


def test_what_the_note_says_is_what_the_command_tool_does(tmp_path):
    """The call and the note its answer carried are a real builder's."""
    (tmp_path / "task-management-dashboard").mkdir()
    command = [".venv/bin/python", "-c", "import sqlalchemy; print(sqlalchemy.__version__)"]

    rewritten, said = _code_on_the_command_line_as_a_file(command, str(tmp_path), "task-management-dashboard")

    assert rewritten[0] == ".venv/bin/python" and re.fullmatch(r"tmp-inline-[0-9a-f]{8}\.py", rewritten[1])
    assert said == (
        "Ran the code you passed on the command line from `task-management-dashboard/tmp-inline-24ed957b.py`. It was "
        "saved there so what ran can be read afterwards; the harness removes the file itself before the next test "
        "round and at release - do not delete it.")


def test_every_language_the_sandbox_refuses_code_for_runs_it_from_a_file(workspace, ran):
    """Owner, 2026-10-20: a fix that works for one language works for the others, from the
    harness's own tables. The rewrite knew only Python and Node, while the sandbox refuses
    code on the command line for Ruby, PHP, Elixir and Scala too."""
    _run(workspace, ["ruby", "-e", "puts File.exist?('Gemfile')"])
    _run(workspace, ["php", "-r", "echo PHP_VERSION;"])

    (ruby, _), (php, _) = ran
    assert ruby[0] == "ruby" and ruby[1].endswith(".rb") and is_scratch(ruby[1])
    assert (workspace / ruby[1]).read_text() == "puts File.exist?('Gemfile')\n"
    assert php[1].endswith(".php") and (workspace / php[1]).read_text() == "<?php\necho PHP_VERSION;\n"


def test_the_table_covers_every_program_refused_for_code_in_an_argument():
    from app.tools.sandbox import _WHY_THE_ARGUMENT_IS_REFUSED, CODE_AS_A_FILE

    refused = {program for program, why in _WHY_THE_ARGUMENT_IS_REFUSED.items() if why == "eval"}
    # Code beside a build: a file is not the same command, so the refusal stands.
    assert refused - set(CODE_AS_A_FILE) == {"rake", "mix"}


def _released(monkeypatch, root):
    """Up to the release's decision, with a suite that passes: the release has decided and nothing else is needed."""
    from types import SimpleNamespace

    from app.graph import delivery

    monkeypatch.setattr(delivery.suite, "is_locked", lambda _: True)
    monkeypatch.setattr(delivery.suite, "run", lambda _: SimpleNamespace(failing=lambda: [], summary=lambda: "1 passed", ran=True))
    monkeypatch.setattr(delivery.suite, "vacuous_green", lambda _, __: [])
    monkeypatch.setattr(delivery.suite, "deferred", lambda _: {})
    monkeypatch.setattr(delivery, "_unit_tests_failing", lambda _: [])
    monkeypatch.setattr(delivery, "_root", lambda _: str(root))

    class _Decided(Exception):
        pass

    def _decided(*_, **__):
        raise _Decided

    monkeypatch.setattr("app.decisions.record_decision", _decided)
    with pytest.raises(_Decided):
        delivery.release({"release_attempts": 0}, {"configurable": {}}, SimpleNamespace(judgement_model=None))


def test_the_release_removes_them_from_the_workspace_s_root_and_the_project(workspace, monkeypatch):
    """The root is outside the sweep, a project file may have no record of a stage, and the name may be quoted."""
    project = next(path for path in workspace.iterdir() if path.is_dir() and not path.name.startswith("."))
    at_the_root = workspace / "tmp-inline-5af57a06.py"
    unrecorded = project / "tmp-inline-08b16036.cjs"
    for path in (at_the_root, unrecorded):
        path.write_text("print(1)\n")
    (project / "NOTES.md").write_text("see tmp-inline-08b16036.cjs\n")

    _released(monkeypatch, workspace)

    assert not at_the_root.exists() and not unrecorded.exists()


def test_the_release_leaves_a_stage_s_own_file_of_a_like_name(workspace, monkeypatch):
    project = next(path for path in workspace.iterdir() if path.is_dir() and not path.name.startswith("."))
    kept = [project / "tmp-inline-notes.py", workspace / "tmp-inline-5af57a06.py.md"]
    for path in kept:
        path.write_text("kept\n")

    _released(monkeypatch, workspace)

    assert all(path.exists() for path in kept)
