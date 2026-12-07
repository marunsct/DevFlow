"""The parse refusal named a line number and never showed the line.

Measured on one run's `test_round_0`: an `edit_artifact` refused with
"Node cannot parse this file on line 26: SyntaxError: Unexpected token '}'",
sent again unchanged, and again, and again - four attempts, the last two
answered only by the repeat guard, before the stage gave up and rewrote the
whole file instead.

The agent had the number and not the text, and the text is what it was about to
rewrite. `Refusing to write ... Node cannot parse this file` is the largest
single refusal category in the stored transcripts, at 45 occurrences.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.analysis.javascript_parse import parse_error

UNBALANCED = """// app
const KEY = "tasks";

function loadTasks() {
  return [];
}

function addTask(t) {
  const tasks = loadTasks();
  tasks.push(t);
  return tasks;
}
}
"""


def test_the_refusal_quotes_the_line_it_names_with_its_neighbours(tmp_path: Path):
    """The content being refused is numbered, not the file on disk, and the bracket-balance explanation stays."""
    note = parse_error(tmp_path / "app.js", UNBALANCED)
    if note is None:
        pytest.skip("node --check is not available in this environment")

    assert "on line 13" in note
    assert "This is what you sent, around that line" in note
    assert "13 | }" in note and "11 |   return tasks;" in note and "9 |   const tasks" in note
    assert "The brackets do not balance" in note and "node --check" in note


def test_a_file_that_parses_says_nothing(tmp_path: Path):
    assert parse_error(tmp_path / "app.js", "const a = 1;\nfunction b() { return a; }\n") is None
