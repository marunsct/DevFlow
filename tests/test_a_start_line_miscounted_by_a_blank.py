"""A range whose end is right and whose start was miscounted is applied.

Reads come back without line numbers, so a model counts them. One run's
`specialist_backend_2` read lines 201-254 of `app.js`, whose line 201 is blank,
and sent `start_line=201` for the comment on line 202, with `end_line=254` and an
`expect_end` naming line 254 correctly. It was refused, re-read the file, and
sent the identical call again.
"""

from __future__ import annotations

import pytest

from app.tools.repository import RepositoryToolError, replace_approved_lines

_FILE = (
    "export function render() {}\n"   # 1
    "\n"                              # 2
    "// -- Initialization --\n"       # 3
    "export function init() {\n"      # 4
    "  render();\n"                   # 5
    "}\n"                             # 6
    "if (ok) {\n"                     # 7
    "  init();\n"                     # 8
    "}\n"                             # 9
)

_NEW = "// -- Initialization --\nexport function init() {\n  render([]);\n}\n"


@pytest.fixture
def project(tmp_path):
    (tmp_path / "app.js").write_text(_FILE, encoding="utf-8")
    return tmp_path


def _read(project) -> str:
    return (project / "app.js").read_text(encoding="utf-8")


def test_a_blank_line_taken_for_none_is_forgiven(project):
    result = replace_approved_lines(
        project, "app.js", 2, 9, _NEW,
        expect_start="// -- Initialization --", expect_end="  init();\n}",
    )

    assert result["status"] == "edited"
    assert _read(project) == "export function render() {}\n\n" + _NEW
    assert "Line 2 was miscounted" in result["detail"]


def test_a_multi_line_expect_end_may_pin_its_first_or_its_last_line():
    """Callers send the pin and what follows it, or the range's last lines."""
    from app.tools.repository import _the_lines_expect_end_may_pin

    assert _the_lines_expect_end_may_pin("  init();\n}\n") == ["init();", "}"]
    assert _the_lines_expect_end_may_pin("}") == ["}"]


@pytest.mark.parametrize("content, start, end, expect_end", [
    (_FILE, 2, 8, "}"),
    ("\n" * 10 + _FILE, 1, 19, "}"),
    ("// -- Initialization --\n" + _FILE, 3, 10, "}"),
], ids=["an end that is wrong too", "a start too far away to be a miscount", "an ambiguous start"])
def test_a_range_it_cannot_settle_is_still_refused(project, content, start, end, expect_end):
    (project / "app.js").write_text(content, encoding="utf-8")
    with pytest.raises(RepositoryToolError):
        replace_approved_lines(project, "app.js", start, end, _NEW,
                               expect_start="// -- Initialization --", expect_end=expect_end)
    assert _read(project) == content


# Over 25 runs, 17 of 52 refusals pinned the right line without its last
# characters - `function loadTasks()` for `function loadTasks() {` - and were
# told the line was "not in the file at all". One run sent
# expect_start='"    "scripts": {"' for the line `"scripts": {`.


@pytest.mark.parametrize("content, start, end, new, expect_start, wanted", [
    ('{\n  "name": "x",\n  "scripts": {\n    "test": "a"\n  }\n}\n', 3, 5,
     '  "scripts": {\n    "test": "b"\n  }', '"    "scripts": {"', '"test": "b"'),
    ("function loadTasks() {\n  return [];\n}\n", 1, 3, "function loadTasks() {\n  return ['a'];\n}",
     "function loadTasks()", "return ['a'];"),
], ids=["quoted as a string literal", "without its end"])
def test_a_line_pinned_near_enough_still_pins_it(tmp_path, content, start, end, new, expect_start, wanted):
    (tmp_path / "f.txt").write_text(content, encoding="utf-8")

    replace_approved_lines(tmp_path, "f.txt", start, end, new, expect_start=expect_start)

    assert wanted in (tmp_path / "f.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("content, end, expect_start, refusal", [
    ("alpha\nbeta\n", 1, '"beta"', ""),
    ("});\nx();\n", 1, "}", "not what you expected"),  # `}` or `if (` names half the file
    ("function saveTasks() {\n}\nfunction loadTasks() {\n}\n", 2, "function loadTasks()", "not what you expected"),
], ids=["a quoted line that is not the line", "a short prefix", "a prefix of a different line"])
def test_a_pin_that_is_not_the_line_is_still_refused(tmp_path, content, end, expect_start, refusal):
    (tmp_path / "f.txt").write_text(content, encoding="utf-8")

    with pytest.raises(RepositoryToolError, match=refusal):
        replace_approved_lines(tmp_path, "f.txt", 1, end, "x", expect_start=expect_start)

    assert (tmp_path / "f.txt").read_text(encoding="utf-8") == content
