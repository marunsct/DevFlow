"""An ambiguity message must be able to tell the copies it found apart.

`edit_artifact` on text that appears more than once reports where each copy is
and what surrounds it, so the agent can extend its `find` or use
`replace_lines` instead. Both halves assumed one match per line.

Measured on one run, where two stages sent `find: "}"` against a 40-line
file and were answered:

    That text appears 12 times in 'simple-to-do-list-app/app.js', so it is
    ambiguous which one to change. It starts at lines 7, 12, 12, 12, 13, 15,
    21, 26, 29, 30, 34 and 40. Either add whichever of these surrounding lines
    differs between them to your `find` ... A position is never ambiguous, and
    the numbers are in the list above.

`12, 12, 12` is one line holding three matches printed three times. The message
then points at "the numbers in the list above" as the way to pick one, and a
repeated number picks nothing. The context blocks have the same fault from the
other side: three byte-identical quotes of the same surrounding lines, in the
helper whose stated purpose is to "show the lines that differ".

A third disagreement sits underneath both. The count is `str.count`, which does
not count overlapping matches, and the scan advanced one character at a time,
which does - so `find: "aa"` against `aaaa` reported "appears 2 times ... It
starts at lines 1, 1 and 1".

Nothing here is about any language. A duplicated brace, a repeated `end`, a
second `</div>`, two `pass` statements: the message is the same one, and it is
reached by copying text the file holds twice.
"""

from __future__ import annotations

import pytest

from app.tools.repository import RepositoryToolError, edit_approved_artifact

#: One run's shape, reduced: one line holding three copies of the `find`,
#: and a fourth on a line of its own.
THREE_ON_ONE_LINE = (
    "function a() {\n"
    "  if (p) { x(); } else if (q) { y(); } else { z(); }\n"
    "}\n"
)


def _refused(tmp_path, text: str, find: str) -> str:
    """The message a stage receives for an ambiguous `find`, through the tool."""
    root = tmp_path / "workspace"
    (root / "app").mkdir(parents=True)
    (root / "app" / "app.js").write_text(text)

    with pytest.raises(RepositoryToolError) as raised:
        edit_approved_artifact(str(root), "app/app.js", find, "changed")

    return str(raised.value)


@pytest.mark.parametrize(
    ("text", "find", "count", "where"),
    [
        # A line holding three matches is named once, with how many it holds.
        (THREE_ON_ONE_LINE, "}", "appears 4 times", "starts at lines 2 (3 times) and 3."),
        ("a a a\n", "a", "appears 3 times", "starts at line 1 (3 times)."),
        # A single match per line reads as it always did.
        ("alpha\nbeta\nalpha\n", "alpha", "appears 2 times", "starts at lines 1 and 3."),
        ("ab\nab\n", "ab", "appears 2 times", "starts at lines 1 and 2."),
        # Overlapping matches: `str.count` is what the sentence quotes, so the list agrees with it.
        ("aaaa\n", "aa", "appears 2 times", "starts at line 1 (2 times)."),
        ("....\n", "..", "appears 2 times", "starts at line 1 (2 times)."),
    ],
    ids=["three-on-one-line", "every-match-on-one-line", "one-per-line", "adjacent-lines", "overlap-aa", "overlap-dots"],
)
def test_the_count_and_the_lines_it_lists_agree(tmp_path, text, find, count, where):
    message = _refused(tmp_path, text, find)

    assert count in message and where in message, message
    assert "12, 12" not in message and "lines 2, 2" not in message and "1, 1" not in message


def test_three_copies_on_one_line_are_quoted_once_with_the_line_itself(tmp_path):
    """Three copies on line 2 got three byte-identical quotes of lines 1 and 3; the lines around it cannot tell three
    copies on one line apart, so the line itself is shown and the message says so."""
    message = _refused(tmp_path, THREE_ON_ONE_LINE, "}")

    assert message.count("on line 2") == 1, message
    assert "if (p) { x(); } else if (q) { y(); } else { z(); }" in message
    assert "3 times on this line" in message
    # `replace_lines` takes a whole line, so it cannot pick one of three.
    assert "same line" in message


def test_copies_on_different_lines_are_quoted_with_what_surrounds_each(tmp_path, monkeypatch):
    """Which is the right advice there, and must not be lost where the stage has `replace_lines`."""
    monkeypatch.setenv("LINE_EDITS", "on")

    message = _refused(tmp_path, "head\nalpha\ntail\nother\nalpha\nlast\n", "alpha")

    assert "the copy at line 2" in message and "the copy at line 5" in message
    assert "head" in message and "other" in message
    assert "replace_lines" in message
