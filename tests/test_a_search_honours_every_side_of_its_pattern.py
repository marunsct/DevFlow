"""`grep` finds the lines every side of an `a|b` pattern names, and never answers every line for code holding `||`.

After TR.5 (tool review 2026-11-26) a pattern written as a regular expression was matched as one when no line held it
as plain text. Two cases were still wrong. A pattern such as `create_note|^class ` was split at `|` and each side
searched as plain text first: `create_note` was found, so the result stopped there and the `^class ` side - an anchor
no line holds as text - was silently missing, with no note. And code holding `||`, such as `x || y`, that no line
held as plain text compiled as an expression with an empty side, which matches every line: the answer listed the
whole workspace as matching.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.agents.workspace_backend import WorkspaceBackend
from tests.a_role_agent import run_a_role_agent

SOURCE = (
    "import os\n"
    "class NoteStore:\n"
    "    def list_notes(self):\n"
    "        return []\n"
    "def create_note(title):\n"
    "    return {'title': title}\n"
    "if (a || b) { run() }\n"
)
SPEC = "# Title\n## Scope\nSome text\n- one point\n"


def _workspace(root: Path) -> Path:
    (root / "src").mkdir()
    (root / "src" / "store.py").write_text(SOURCE, encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "spec.md").write_text(SPEC, encoding="utf-8")
    return root


def _found(root: Path, pattern: str, path: str = "/") -> list[str]:
    result = WorkspaceBackend(root_dir=str(_workspace(root)), virtual_mode=True).grep(pattern, path=path)
    return sorted(match["text"] for match in result.matches or [])


@pytest.mark.parametrize("pattern, path, wanted", [
    ("create_note|^class ", "/src", ["class NoteStore:", "def create_note(title):"]),
    ("def list_|^class ", "/src", ["    def list_notes(self):", "class NoteStore:"]),
    ("Scope|^- ", "/docs", ["## Scope", "- one point"]),
], ids=["plain side first", "indented plain side", "a list item anchor"])
def test_a_side_written_as_an_expression_is_found_beside_a_plain_side(tmp_path, pattern, path, wanted):
    assert _found(tmp_path, pattern, path) == wanted


def test_code_holding_two_bars_that_no_line_holds_matches_no_line(tmp_path):
    assert _found(tmp_path, "x || y") == []


def test_code_holding_two_bars_that_a_line_holds_is_found_as_written(tmp_path):
    assert _found(tmp_path, "a || b") == ["if (a || b) { run() }"]


def test_plain_sides_alone_are_still_found_each(tmp_path):
    assert _found(tmp_path, "list_notes|create_note") == ["    def list_notes(self):", "def create_note(title):"]


def _the_answer_to(tmp_path, monkeypatch, pattern: str, path: str) -> str:
    call = AIMessage(content="", tool_calls=[{"name": "grep", "args": {"pattern": pattern, "path": path}, "id": "g1"}])
    requests = run_a_role_agent(_workspace(tmp_path), monkeypatch, [call])
    return next(m.content for m in requests[1] if isinstance(m, ToolMessage))


def test_the_stage_is_told_how_a_split_pattern_matched(tmp_path, monkeypatch):
    answer = _the_answer_to(tmp_path, monkeypatch, "create_note|^class ", "/src")

    assert "class NoteStore" in answer and "def create_note" in answer
    assert "regular expression" in answer


def test_the_stage_is_told_two_bars_were_searched_as_plain_text_only(tmp_path, monkeypatch):
    answer = _the_answer_to(tmp_path, monkeypatch, "x || y", "/src")

    assert "plain text only" in answer
    assert "import os" not in answer


@pytest.mark.parametrize("pattern", ["x || y", "create_note|^class "], ids=["every line", "split"])
def test_the_notes_use_none_of_the_banned_words(tmp_path, monkeypatch, pattern):
    note = _the_answer_to(tmp_path, monkeypatch, pattern, "/src").split("\n\n")[0]

    for word in ("task", "tasks", "to-do", "todo", "button", "click", "checkbox"):
        assert not re.search(rf"\b{re.escape(word)}\b", note, re.IGNORECASE), word
