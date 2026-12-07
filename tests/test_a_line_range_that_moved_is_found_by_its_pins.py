"""A `replace_lines` whose line numbers are off is applied where both pins agree, and otherwise told where the line is.

`expect_start` pins only the first line, so shifting a range by the offset it moved would delete whatever now sits at
its other end: with one pin the edit is refused, and the refusal names where the line is now. Measured shapes:

- three of one run's ten costly failures were "Read the file again and use the new line numbers", each with the
  expected line two or three lines away (`export function renderTaskList(...)` asked at 195, at 197 both times);
- six of another run's twelve costly failures were this refusal, every one recoverable, which `expect_end` lets the
  tool apply itself;
- a stage that miscounted (`let filterMode = 'all';` sent as line 151, at 154) was told "the numbering has moved
  since you read it", believed its copy stale, read the file twice more and rewrote all 295 lines;
- `expect_end="});"` with `end_line=24` for a listener whose `});` is line 25: refused twice for unbalanced brackets,
  and the same shape a dozen times across the sprint.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.tools.repository import RepositoryToolError, read_text_file, replace_approved_lines, write_approved_artifact

BODY = "alpha\nbeta\ngamma\ndelta\nepsilon\n"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    write_approved_artifact(tmp_path, "app/a.js", BODY)
    return tmp_path


def _refusal(root: Path, *args, path: str = "app/a.js") -> str:
    with pytest.raises(RepositoryToolError) as caught:
        replace_approved_lines(root, path, *args)
    return str(caught.value)


@pytest.mark.parametrize("asked_at, expected, said", [
    (2, "delta", "It is line 4 now, 2 lines further down"),
    (4, "beta", "It is line 2 now, 2 lines further up"),
    (2, "gamma", "It is line 3 now, 1 line further down"),
])
def test_a_stale_start_is_refused_with_where_the_line_is_now(project, asked_at, expected, said):
    message = _refusal(project, asked_at, asked_at, "X", expected)

    assert said in message
    assert "do not need to read the file again" in message
    assert read_text_file(project, "app/a.js") == BODY


def test_the_position_the_refusal_gives_is_one_the_next_call_succeeds_with(project):
    assert "start_line=4" in _refusal(project, 2, 2, "X", "delta")

    result = replace_approved_lines(project, "app/a.js", 4, 4, "DELTA", "delta")

    assert result["status"] == "edited"
    assert read_text_file(project, "app/a.js") == "alpha\nbeta\ngamma\nDELTA\nepsilon\n"


def test_a_miscount_is_named_as_a_cause_beside_a_change_to_the_file(tmp_path):
    write_approved_artifact(tmp_path, "app/a.txt", "".join(f"line {n}\n" for n in range(1, 11)))

    message = _refusal(tmp_path, 4, 5, "changed\n", "line 7", path="app/a.txt")

    assert "numbering has moved since you read it" not in message
    assert "the line was counted wrong" in message and "the file changed after you read it" in message
    assert "It is line 7 now, 3 lines further down" in message and "start_line=7" in message


def test_text_that_is_gone_is_said_to_be_gone(project):
    message = _refusal(project, 2, 2, "X", "not in this file")

    assert "not in the file at all now" in message and "Read the file again" in message


def test_several_copies_are_all_named(tmp_path):
    write_approved_artifact(tmp_path, "app/b.js", "x\nsame\ny\nsame\nz\nsame\n")

    message = _refusal(tmp_path, 1, 1, "X", "same", path="app/b.js")

    assert "appears 3 times now" in message and "lines 2, 4, 6" in message


def test_whitespace_around_the_expected_line_is_ignored(project):
    assert replace_approved_lines(project, "app/a.js", 3, 3, "X", "   gamma  ")["status"] == "edited"


SIX = "// header\n// blank\nconst a = 1;\nconst b = 2;\nconst c = 3;\n// tail\n"


@pytest.fixture
def six(tmp_path):
    (tmp_path / "app.js").write_text(SIX)
    return tmp_path


def _pinned(root, **overrides):
    arguments = {"start_line": 3, "end_line": 5, "content": "X\nY\nZ\n",
                 "expect_start": "const a = 1;", "expect_end": "const c = 3;", **overrides}
    return replace_approved_lines(str(root), "app.js", **arguments)


@pytest.mark.parametrize("now, written, said", [
    pytest.param("// extra\n" + SIX, "// extra\n// header\n// blank\nX\nY\nZ\n// tail\n", "further down", id="down"),
    pytest.param(SIX.replace("// blank\n", ""), "// header\nX\nY\nZ\n// tail\n", "further up", id="up"),
])
def test_a_range_pinned_at_both_ends_that_moved_is_applied_where_it_now_is(six, now, written, said):
    (six / "app.js").write_text(now)

    result = _pinned(six)

    assert (six / "app.js").read_text() == written
    assert "numbering had moved" in result["detail"] and said in result["detail"]


def test_a_range_pinned_at_both_ends_that_did_not_move_says_nothing_of_it(six):
    assert "numbering had moved" not in _pinned(six)["detail"]


@pytest.mark.parametrize("now, overrides", [
    pytest.param("// extra\n" + SIX, {"expect_end": ""}, id="only the start pinned"),
    pytest.param("// pad\n" + SIX.replace("const b", "INSERTED\nconst b"), {}, id="the range changed size"),
    pytest.param("// pad\n" + SIX.replace("// tail", "const c = 3;"), {}, id="two candidates for the end"),
])
def test_a_moved_range_the_pins_cannot_place_for_sure_is_refused(six, now, overrides):
    (six / "app.js").write_text(now)

    with pytest.raises(RepositoryToolError):
        _pinned(six, **overrides)

    assert (six / "app.js").read_text() == now


def test_the_tool_applies_a_moved_range_given_both_ends(six):
    from app.tools.agent_toolkit import build_line_replace_tool

    (six / "app.js").write_text("// extra\n" + SIX)

    result = build_line_replace_tool(str(six)).invoke({
        "relative_path": "app.js", "start_line": 3, "end_line": 5, "content": "X\nY\nZ\n",
        "expect_start": "const a = 1;", "expect_end": "const c = 3;"})

    assert "error" not in result
    assert (six / "app.js").read_text() == "// extra\n// header\n// blank\nX\nY\nZ\n// tail\n"


def test_the_prompt_tells_the_agent_to_send_both_ends(six, monkeypatch):
    from workflow_nodes import a_role_agent, an_answer

    monkeypatch.setenv("DATA_DIR", str(six / "data"))
    monkeypatch.setenv("LINE_EDITS", "on")

    _, model = a_role_agent(six, an_answer())

    system = str(model.requests[0]["messages"][0].content)
    assert "`replace_lines`" in system and "`expect_end`" in system


UI = """\
export function render(tasks, list) {
  tasks.forEach(task => {
    const checkbox = document.createElement('input');
    checkbox.addEventListener('change', () => {
      toggleTask(task.id);
      render();
    });
    list.appendChild(checkbox);
  });
}
"""
LISTENER = "    checkbox.addEventListener('click', () => {\n      toggleTask(task.id);\n      render();\n    });"
LISTENER_START = "checkbox.addEventListener('change', () => {"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


@needs_node
def test_an_end_one_short_of_its_pin_is_taken_to_the_pin(tmp_path):
    (tmp_path / "ui.js").write_text(UI, encoding="utf-8")

    result = replace_approved_lines(tmp_path, "ui.js", 4, 6, LISTENER, expect_start=LISTENER_START, expect_end="});")

    written = (tmp_path / "ui.js").read_text(encoding="utf-8")
    assert "addEventListener('click'" in written and "'change'" not in written and written.count("});") == 2
    assert "Replaced lines 4-7 of 10, not 4-6" in result["detail"] and "`expect_end` names line 7" in result["detail"]


@needs_node
@pytest.mark.parametrize("end", [8, 7], ids=["an edit that parses as sent", "an end where its pin says"])
def test_an_end_the_file_does_not_refuse_is_applied_as_sent(tmp_path, end):
    """The pin is consulted only for an edit already refused: `});` closes many blocks."""
    (tmp_path / "ui.js").write_text(UI, encoding="utf-8")

    result = replace_approved_lines(tmp_path, "ui.js", 4, end, LISTENER, expect_start=LISTENER_START, expect_end="});")

    assert f"Replaced lines 4-{end} of 10." in result["detail"]


@needs_node
def test_with_no_pin_nearby_an_unbalanced_edit_is_still_refused(tmp_path):
    (tmp_path / "ui.js").write_text(UI, encoding="utf-8")

    with pytest.raises(RepositoryToolError, match="cannot parse"):
        replace_approved_lines(tmp_path, "ui.js", 4, 6, LISTENER, expect_start=LISTENER_START,
                               expect_end="nothing like this")

    assert (tmp_path / "ui.js").read_text(encoding="utf-8") == UI
