"""Once a stage's reading is withheld, the command tool does not read for it.

Measured live: a fixer had its read tools withheld for re-reading files it
already held. It then read the same files with `cat` and listed the same
folders with `ls` through the command tool, about ten calls in two minutes,
until its budget ran out with nothing written.
"""
from __future__ import annotations

import re

import pytest

from app.agents import settled_answer
from app.tools import seen_content
from app.tools.agent_toolkit import build_terminal_command_tool

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture
def ran(monkeypatch):
    calls = []
    from app.tools.sandbox import SandboxExecutor

    seen_content.forget_everything()

    monkeypatch.setattr(SandboxExecutor, "execute", staticmethod(lambda **kw: calls.append(kw["command"]) or {"returncode": "0"}))
    return calls


def _run(tmp_path, argv):
    return build_terminal_command_tool(str(tmp_path), "ui_ux").func(command=argv)


def _workspace(tmp_path):
    """Two files the stage has seen as they are, as the memory hands them over."""
    files = {"app/src/App.tsx": "export const App = () => null;\n", "app/src/main.tsx": "import { App } from './App';\n"}
    for relative, text in files.items():
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text(text)
        seen_content.remember(relative, text)
    return tmp_path


def test_a_look_is_refused_once_reading_is_withheld(tmp_path, monkeypatch, ran):
    monkeypatch.setattr(settled_answer, "the_read_tool_is_withheld", lambda: True)
    _workspace(tmp_path)

    result = _run(tmp_path, ["cat", "app/src/App.tsx"])

    assert ran == []
    assert "reading is done for this stage" in result["error"]
    assert not BANNED.search(result["error"])


def test_a_look_runs_while_reading_is_allowed(tmp_path, monkeypatch, ran):
    monkeypatch.setattr(settled_answer, "the_read_tool_is_withheld", lambda: False)
    _workspace(tmp_path)

    _run(tmp_path, ["cat", "app/src/App.tsx"])

    assert ran == [["cat", "app/src/App.tsx"]]


def _installed_and_built(root):
    (root / "app" / ".venv" / "bin").mkdir(parents=True)
    (root / "app" / ".venv" / "bin" / "python").write_text("")
    (root / "app" / "dist").mkdir()
    (root / "app" / "dist" / "index.js").write_text("x")


def _a_database(root):
    (root / "app" / "data").mkdir()
    (root / "app" / "data" / "app.db").write_bytes(b"SQLite format 3\x00")


@pytest.mark.parametrize("arrange, argv", [
    pytest.param(lambda root: None, ["npm", "run", "build"], id="a command that is not a look"),
    pytest.param(_installed_and_built, ["ls", "app/.venv/bin/python"], id="an installed folder"),
    pytest.param(_installed_and_built, ["ls", "app/dist"], id="a built folder"),
    pytest.param(_a_database, ["find", "app/data", "-type", "f"], id="a folder holding what is not text"),
    pytest.param(lambda root: None, ["ls", "app/missing"], id="a path that is not there"),
    pytest.param(lambda root: (root / "app" / "src" / "store.ts").write_text("export const store = {};\n"),
                 ["cat", "app/src/store.ts"], id="a file this stage never saw"),
    pytest.param(lambda root: (root / "app" / "src" / "App.tsx").write_text("export const App = () => 'changed';\n"),
                 ["cat", "app/src/App.tsx"], id="a file changed since this stage saw it"),
    pytest.param(lambda root: (root / "app" / "tests").mkdir(), ["ls", "-la", "app/tests/"], id="an empty folder"),
])
def test_once_reading_is_withheld_a_command_showing_what_the_memory_does_not_hold_still_runs(
        tmp_path, monkeypatch, ran, arrange, argv):
    """Measured live: 49 of 70 refused looks were at what the memory never shows - `ls .venv/bin/python`, `ls dist`
    (the build's output), `find data -type f` (where a stale database was) - and each was told it only showed what it
    already had. `ls -la tests/` on an empty folder was refused four times running."""
    monkeypatch.setattr(settled_answer, "the_read_tool_is_withheld", lambda: True)
    _workspace(tmp_path)
    arrange(tmp_path)

    _run(tmp_path, argv)

    assert ran == [argv]


@pytest.mark.parametrize("argv, working_directory", [
    (["ls", "app/src"], None),
    (["head", "-n", "20", "app/src/main.tsx"], None),
    (["ls", "src"], "app"),
])
def test_once_reading_is_withheld_a_look_at_what_the_memory_holds_is_refused(
        tmp_path, monkeypatch, ran, argv, working_directory):
    monkeypatch.setattr(settled_answer, "the_read_tool_is_withheld", lambda: True)
    _workspace(tmp_path)
    tool = build_terminal_command_tool(str(tmp_path), "ui_ux")

    result = tool.func(command=argv, working_directory=working_directory)

    assert "reading is done" in result["error"] and ran == []
