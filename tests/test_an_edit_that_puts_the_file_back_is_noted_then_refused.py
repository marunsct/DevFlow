"""An edit that puts a file back into a state it already had this stage is noted, and refused once noted twice.

The repeat guard wants byte-identical calls and the no-op refusal wants `replace` to equal what it replaces; a
successful edit with new arguments passed both, so the file oscillated. Measured on one run, `defect_fix_1_0`: 67
tool calls against a 40-call budget, its edits running `console.log(...)` -> `global.console.log(...)` ->
`console.log(...)`, each "edited". Of the three stages ever given the note, two stopped after one; the third,
`test_round_1`, was told five times and went on swapping one line between four spellings for eight edits.
"""

from __future__ import annotations

import pytest

from app.agents import stage_memory
from app.tools import seen_content
from app.tools.repository import RepositoryToolError, edit_approved_artifact, read_text_file, write_approved_artifact

SOURCE = "export function add(text) {\n  console.log(`Adding: ${text}`);\n  return text;\n}\n"
NOTE = "back into a state it already had"


@pytest.fixture(autouse=True)
def _forget():
    seen_content.forget_everything()
    stage_memory.forget_everything()
    yield
    seen_content.forget_everything()
    stage_memory.forget_everything()


@pytest.fixture
def project(tmp_path):
    (tmp_path / "app.js").write_text(SOURCE, encoding="utf-8")
    read_text_file(tmp_path, "app.js")
    return tmp_path


def _edit(root, find, replace, path="app.js"):
    return edit_approved_artifact(root, path, find, replace)


def test_the_measured_oscillation_is_noted_on_the_return_and_still_applied(project):
    there = _edit(project, "console.log(`Adding", "global.console.log(`Adding")
    back = _edit(project, "global.console.log(`Adding", "console.log(`Adding")

    assert NOTE not in (there.get("note") or "")
    assert "back into a state it already had earlier in this stage" in back["note"]
    assert "undoes a change made here" in back["note"]
    assert back["status"] == "edited" and (project / "app.js").read_text(encoding="utf-8") == SOURCE


def test_a_three_way_cycle_is_noted_on_the_return(project):
    _edit(project, "return text;", "return text.trim();")
    _edit(project, "return text.trim();", "return String(text);")

    assert NOTE in (_edit(project, "return String(text);", "return text;").get("note") or "")


def test_a_return_to_the_state_a_write_created_is_noted(tmp_path):
    write_approved_artifact(tmp_path, "notes-app/app.js", SOURCE)
    _edit(tmp_path, "console.log(`Adding", "global.console.log(`Adding", "notes-app/app.js")

    back = _edit(tmp_path, "global.console.log(`Adding", "console.log(`Adding", "notes-app/app.js")

    assert NOTE in (back.get("note") or "")


@pytest.mark.parametrize("steps", [
    pytest.param([("return text;", "return text.trim();")], id="the first edit of a stage"),
    pytest.param([("console.log(`Adding", "global.console.log(`Adding"), ("return text;", "return text.trim();")],
                 id="an edit that moves forward"),
])
def test_an_edit_to_a_new_state_says_nothing_of_it(project, steps):
    results = [_edit(project, find, replace) for find, replace in steps]

    assert NOTE not in (results[-1].get("note") or "")


def test_another_stage_does_not_inherit_this_one_s_history(project):
    _edit(project, "console.log(`Adding", "global.console.log(`Adding")
    seen_content.forget_everything()

    assert NOTE not in (_edit(project, "global.console.log(`Adding", "console.log(`Adding").get("note") or "")


START = "function f() {\n  let id = ++n;\n  return id;\n}\n"


@pytest.fixture
def toggled(tmp_path):
    """Three edits swapping one line back and forth: the note has been given twice."""
    write_approved_artifact(tmp_path, "p/app.js", START)
    for find, replace in [("let id = ++n;", "let id = n++;"), ("let id = n++;", "let id = ++n;"),
                          ("let id = ++n;", "let id = n++;")]:
        edit_approved_artifact(tmp_path, "p/app.js", find=find, replace=replace)
    return tmp_path


def test_a_return_after_two_notes_is_refused_and_told_to_look_elsewhere(toggled):
    before = (toggled / "p" / "app.js").read_text(encoding="utf-8")

    with pytest.raises(RepositoryToolError) as raised:
        edit_approved_artifact(toggled, "p/app.js", find="let id = n++;", replace="let id = ++n;")

    assert "told that twice already" in str(raised.value)
    assert "look at a different part of the code" in str(raised.value)
    assert (toggled / "p" / "app.js").read_text(encoding="utf-8") == before


def test_after_two_notes_a_new_state_or_another_file_is_still_edited(toggled):
    write_approved_artifact(toggled, "p/other.js", "const a = 1;\n")

    onward = edit_approved_artifact(toggled, "p/app.js", find="let id = n++;", replace="let id = crypto.randomUUID();")
    other = edit_approved_artifact(toggled, "p/other.js", find="const a = 1;", replace="const a = 2;")

    assert onward["status"] == "edited" and other["status"] == "edited"
