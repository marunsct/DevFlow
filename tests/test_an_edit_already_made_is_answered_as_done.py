"""An edit whose change is already in the file is answered as done, not as a miss.

Measured across 85 stored runs: the "could not find that text / already been applied" answer fired 247 times in 46
of them, the largest failure class in the corpus. 41 stages re-sent the identical edit as their next call, and 65 read
the file "to confirm it" (18 of those reads refused by the repeated-read guard). Further measured shapes:

- a `replace_lines` sent after `edit_artifact` had already made the same change was refused four times as "not in
  the file at all now", although the line it asked for was line 12;
- a second send of `find: "let tasks = [];"`, `replace: "export let tasks = [];"` still matched inside the
  replacement and would have written `export export let tasks = [];`;
- `specialist_testing_3` sent one `find` six times, varying `replace`; five were answered with a character diff of
  its `find` against the replacement it had written itself.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.tools import seen_content
from app.tools.repository import (
    RepositoryToolError,
    edit_approved_artifact,
    read_text_file,
    replace_approved_lines,
)

FIND = "function saveTasks() {\n  localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));\n}"
REPLACE = ("function saveTasks() {\n  const storage = global.localStorage || localStorage;\n"
           "  storage.setItem(STORAGE_KEY, JSON.stringify(tasks));\n}")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "app.js").write_text(FIND + "\n", encoding="utf-8")
    return tmp_path


def _edit(root: Path, find: str = FIND, replace: str = REPLACE) -> dict:
    return edit_approved_artifact(root, "app.js", find, replace)


def test_a_first_send_is_edited_and_every_later_send_is_already_applied_without_a_second_write(project):
    assert _edit(project)["status"] == "edited"
    after = (project / "app.js").read_text(encoding="utf-8")

    again = [_edit(project) for _ in range(3)]

    assert [result["status"] for result in again] == ["already_applied"] * 3
    assert (project / "app.js").read_text(encoding="utf-8") == after and after.count(REPLACE) == 1


def test_the_answer_says_where_it_is_and_how_to_change_it_further_without_sending_the_model_to_read(project):
    _edit(project)

    result = _edit(project)

    detail = result["detail"]
    assert detail.startswith("This edit is already in") and "Could not find" not in detail
    assert "at line 1" in detail and result["lines"] == 4
    assert "Read the file" not in detail and "nothing to confirm" in detail
    assert "send the text that is there now as `find`" in detail


@pytest.mark.parametrize("find, replace", [
    pytest.param("function nosuchthing() {}", "", id="a deletion"),
    pytest.param("function nosuchthing() {}", "}", id="a replacement too short to recognise"),
    pytest.param("function neverWasHere() {\n  return 1;\n}",
                 "function neverWasHere() {\n  return 2; // a long enough body\n}", id="a genuine miss"),
])
def test_a_miss_the_file_cannot_vouch_for_is_still_an_error(project, find, replace):
    with pytest.raises(RepositoryToolError):
        _edit(project, find, replace)


@pytest.mark.parametrize("name, text, find, replace, written", [
    pytest.param("store.js", "let tasks = [];\nexport function f() {}\n", "let tasks = [];", "export let tasks = [];",
                 "export let tasks = [];\nexport function f() {}\n", id="find at the end of the replacement"),
    pytest.param("styles.css", ".btn { color: red; }\n", "color: red;", "color: red; font-weight: bold;",
                 ".btn { color: red; font-weight: bold; }\n", id="a file with no parse check"),
    pytest.param("notes.md", "# Title\nbody\n", "body\n", "intro\nbody\n", "# Title\nintro\nbody\n",
                 id="find at the end of a multi-line replacement"),
])
def test_an_edit_whose_replacement_contains_its_find_is_not_applied_twice(tmp_path, name, text, find, replace, written):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / name).write_text(text, encoding="utf-8")
    edit_approved_artifact(tmp_path, f"app/{name}", find, replace)

    result = edit_approved_artifact(tmp_path, f"app/{name}", find, replace)

    assert result["status"] == "already_applied"
    assert (tmp_path / "app" / name).read_text(encoding="utf-8") == written


def test_a_find_matching_outside_its_replacement_too_is_not_taken_as_applied(tmp_path):
    """Made in one place, not yet in the other."""
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "a.js").write_text("export let a = 1;\nlet a = 1;\n", encoding="utf-8")

    with pytest.raises(RepositoryToolError):
        edit_approved_artifact(tmp_path, "app/a.js", "let a = 1;", "export let a = 1;")


OLD_IMPORT = "import { createTask, toggleTask, renameTask, deleteTask } from '../app.js';"
NEW_IMPORT = "import { createTask, toggleTask, editTask, filterTasks, deleteTask } from '../app.js';"
SUITE = "import assert from 'node:assert';\nimport { describe, it } from 'node:test';\n" + OLD_IMPORT + "\n\ndescribe('x', () => {});\n"


def test_the_same_change_sent_again_by_line_is_already_applied(tmp_path):
    (tmp_path / "app.test.mjs").write_text(SUITE, encoding="utf-8")
    edit_approved_artifact(tmp_path, "app.test.mjs", OLD_IMPORT, NEW_IMPORT)

    result = replace_approved_lines(tmp_path, "app.test.mjs", 3, 3, NEW_IMPORT, expect_start=OLD_IMPORT)

    assert result["status"] == "already_applied"
    assert "already in 'app.test.mjs', at line 3" in result["detail"]
    assert (tmp_path / "app.test.mjs").read_text(encoding="utf-8").count(NEW_IMPORT) == 1


def test_a_line_that_is_gone_and_not_replaced_is_still_refused(tmp_path):
    (tmp_path / "app.test.mjs").write_text(SUITE.replace(OLD_IMPORT, "// removed"), encoding="utf-8")

    with pytest.raises(RepositoryToolError, match="not what you expected"):
        replace_approved_lines(tmp_path, "app.test.mjs", 3, 3, NEW_IMPORT, expect_start=OLD_IMPORT)


LINE = "t.equal(initial.length, 0, 'initial list is empty');"


@pytest.fixture
def suite(tmp_path):
    (tmp_path / "a.test.js").write_text(f"import t from 'node:test';\n{LINE}\n", encoding="utf-8")
    read_text_file(tmp_path, "a.test.js")
    return tmp_path


def _suite_edit(root, find, replace):
    return edit_approved_artifact(root, "a.test.js", find, replace)


@pytest.mark.parametrize("made, sent_again", [
    pytest.param("assert.strictEqual(initial.length, 0);", "t.assert.strictEqual(initial.length, 0);",
                 id="the measured case"),
    pytest.param("assert.ok(1);", "assert.ok(1);", id="the whole edit again, too short for the file to vouch for"),
])
def test_a_find_this_stage_already_replaced_is_answered_with_what_replaced_it(suite, made, sent_again):
    _suite_edit(suite, LINE, made)

    with pytest.raises(RepositoryToolError) as caught:
        _suite_edit(suite, LINE, sent_again)

    message = str(caught.value)
    assert "already replaced it earlier in this stage" in message and made in message
    assert "send the text above as `find`" in message and "These lines differ" not in message


def test_a_passage_this_stage_never_replaced_keeps_the_diff(suite):
    with pytest.raises(RepositoryToolError) as caught:
        _suite_edit(suite, "t.equal(initial.length, 1, 'wrong');", "x")

    assert "already replaced it earlier in this stage" not in str(caught.value)


def test_re_sending_the_whole_edit_is_already_applied_rather_than_replaced_earlier(suite):
    """Both answers fit; the whole-edit one, a success, must come out."""
    long_enough = "assert.strictEqual(initial.length, 0, 'the list starts empty');"
    _suite_edit(suite, LINE, long_enough)

    again = _suite_edit(suite, LINE, long_enough)

    assert again["status"] == "already_applied"
    assert "already replaced it earlier in this stage" not in again.get("detail", "")


def test_sending_the_replacement_back_as_find_works_as_the_answer_says(suite):
    _suite_edit(suite, LINE, "assert.ok(true);")

    result = _suite_edit(suite, "assert.ok(true);", "assert.ok(false);")

    assert result["status"] == "edited"
    assert "assert.ok(false);" in (suite / "a.test.js").read_text(encoding="utf-8")


def test_another_stage_does_not_inherit_the_record(suite):
    _suite_edit(suite, LINE, "assert.ok(true);")
    seen_content.forget_everything()

    with pytest.raises(RepositoryToolError) as caught:
        _suite_edit(suite, LINE, "assert.ok(false);")

    assert "already replaced it earlier in this stage" not in str(caught.value)
