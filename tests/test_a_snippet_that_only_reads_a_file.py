"""A snippet refused for executing code is usually only reading a file.

`node -e` and `python -c` are refused because they can execute arbitrary code,
and the refusal offers: "put the code in a file inside the project folder, run
the file, then remove it with `delete_artifact`". Three calls, and a scratch
file written into the product folder.

Across the 24 current-generation runs that refusal fired 31 times in 10 of
them, and almost every snippet was reading a file and printing part of it:

    node -e "const pkg = JSON.parse(require('fs').readFileSync('todo-app/package.json','utf8')); ..."
    node -e "const css = fs.readFileSync('/simple-to-do-list-app/style.css', 'utf8'); ..."
    node -e "import('./todo-app/app.js').then(m => console.log(Object.keys(m)))"

None of those needs to execute anything. `read_file` returns the file and
`grep` finds a name inside it, in one call, leaving nothing to delete.

The refusal itself is unchanged - what the snippet can do is why it is refused,
and that does not depend on what this one happened to be for. Only the advice
after it changes, and only when a file it names is really there.

Nothing here parses any language. Every language quotes a path the same way,
and the workspace decides whether a literal is one, so `ruby -e`, `php -r` and
`perl -e` are covered by the same reading.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import CommandNotAllowed, _what_that_snippet_was_reading, validate_command

READS_APP = "require('fs').readFileSync('todo-app/app.js','utf8')"


@pytest.fixture
def a_project(tmp_path):
    """A workspace shaped like the runs this was measured on."""
    project = tmp_path / "todo-app"
    project.mkdir()
    (project / "package.json").write_text('{"type": "module"}\n')
    (project / "app.js").write_text("export const add = () => {};\n")
    (project / "style.css").write_text("body { margin: 0; }\n")
    return tmp_path


def _refused(root, snippet: str) -> str:
    with pytest.raises(CommandNotAllowed) as raised:
        validate_command(["node", "-e", snippet], "testing_specialist", str(root) if root else None)
    return str(raised.value)


def _hint(root, snippet: str) -> str:
    """What the refusal of `node -e <snippet>` adds after its own advice, or ""."""
    _, said, hint = _refused(root, snippet).partition(" Before you do:")
    return said + hint


@pytest.mark.parametrize("snippet, named", [
    ("const pkg = JSON.parse(require('fs').readFileSync('todo-app/package.json','utf8')); console.log(pkg.scripts)",
     "`todo-app/package.json`"),
    # `./app.js` is relative to a directory this validator is not told.
    ("import('./app.js').then(m => console.log(Object.keys(m).join(', ')))", "`todo-app/app.js`"),
    ("const css = require('fs').readFileSync('/todo-app/style.css', 'utf8'); console.log(css)", "`todo-app/style.css`"),
], ids=["the package.json read that fired most", "a relative import", "an absolute workspace path"])
def test_the_refusal_names_the_file_the_snippet_reads(a_project, snippet, named):
    assert named in _hint(a_project, snippet)


def test_the_refusal_names_the_tool_that_does_it_in_one_call_and_still_refuses(a_project):
    """What the snippet can do is why it is refused, whatever this one was for; a snippet that really does need
    to run still needs to be told how."""
    refusal = _refused(a_project, READS_APP)

    assert "is not permitted" in refusal
    assert "Put the code in a file inside the project folder" in refusal
    assert "`read_file` returns that without running anything" in refusal and "`grep`" in refusal
    assert "nothing left to delete" in refusal


def test_it_offers_rather_than_asserts_what_the_snippet_needs(a_project):
    """Some of these require the module and exercise it, which is not reading.

    Replaying the stored refusals, 21 of 36 named a file that is still on
    disk - and one of them was `const app=require('./app.js'); ... global
    .localStorage = ...`, which is executing it. A note that told that
    snippet it was only reading would be wrong about the one thing it is for.
    """
    hint = _hint(a_project, "const app = require('./app.js'); global.localStorage = {}; app.init();")

    assert "names `todo-app/app.js`" in hint
    assert "If what you need is what is in it" in hint and "If you do need to execute it" in hint


@pytest.mark.parametrize(
    "argv",
    [
        ["python3", "-c", "import json; print(json.load(open('todo-app/package.json')))"],
        ["ruby", "-e", "puts File.read('todo-app/app.js')"],
        ["php", "-r", "echo file_get_contents('todo-app/style.css');"],
        ["perl", "-e", "open(F, '<', 'todo-app/app.js'); print <F>;"],
        ["node", "--input-type=module", "-e", "import {readFileSync} from 'fs'; readFileSync('todo-app/app.js')"],
    ],
)
def test_the_file_is_named_whatever_the_runtime(a_project, argv):
    """Called directly: a runtime the sandbox does not install is refused before the snippet is read."""
    assert "todo-app/" in _what_that_snippet_was_reading(argv, str(a_project)), argv


@pytest.mark.parametrize("snippet", [
    "console.log(1 + 1)",
    "require('fs').readFileSync('nowhere/absent.json')",  # not something `read_file` solves
    *(f"console.log('{literal}')" for literal in ["utf8", "Exports:", ", ", "module", "  ", "1.5", "a.b.c.d.e.f.g"]),
])
def test_a_snippet_naming_no_file_there_is_refused_unchanged(a_project, snippet):
    assert _hint(a_project, snippet) == ""


@pytest.mark.parametrize("workspace", [lambda tmp_path: None, lambda tmp_path: tmp_path / "gone"],
                         ids=["no workspace", "a workspace that does not exist"])
def test_no_workspace_is_silent(tmp_path, workspace):
    assert _hint(workspace(tmp_path), "read('a.js')") == ""


def test_a_snippet_that_writes_is_still_only_described_by_what_exists(a_project):
    """This says what is readable; it does not claim the snippet only reads."""
    hint = _hint(a_project, "require('fs').writeFileSync('todo-app/app.js', 'x')")

    assert "`todo-app/app.js`" in hint
    assert "this snippet reads" not in hint


def test_the_list_is_capped(a_project):
    """Past a couple, the snippet was doing something this cannot summarise."""
    hint = _hint(
        a_project,
        "['todo-app/package.json','todo-app/app.js','todo-app/style.css']"
        ".forEach(f => console.log(require('fs').readFileSync(f)))",
    )

    assert hint.count("`todo-app/") <= 3


def test_a_permitted_command_is_unaffected(a_project):
    """The validator must still pass what it always passed."""
    assert validate_command(
        ["node", "--test", "todo-app/app.test.js"], "testing_specialist", str(a_project)
    )[0].endswith("node")
