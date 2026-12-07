"""Nothing compared a whole-file write against the file it replaces.

A rewrite that dropped a function removed it silently - no note, no refusal - and
the next stage to look found the behaviour missing with no record of where it went.
In parallel mode that is not hypothetical: six specialists were writing one
`app.js` in one run, and 17 of 25 stored sprint plans assign one file to
more than one specialist.

Measured on one run, which failed at the milestone revision limit. Its
`todo-app/app.js`, by successful whole-file write, paired strictly by
`tool_call_id` (1,098 calls, none unpaired):

    16:42:39  specialist_ui_ux_1     4748B  18 definitions
    16:53:43  defect_fix_1_0         6906B  28
    16:59:45  defect_fix_1_2         8101B  33
    21:26:29  specialist_backend_0   5322B  28   deleteTask, handleTaskActions gone

2,779 bytes and five definitions removed by one write from a different stage,
among them `handleTaskActions` - the event-delegation handler - and `deleteTask`.
The reviewer then reported, three times until the run died:

    [blocking] correctness: Checkbox toggle handler is missing from init()'s
    event delegation block ... clicking them has no effect
    [blocking] correctness: Filter functionality is entirely missing despite UI
    elements existing

Two rungs, as elsewhere in this module: the loss is named on the first write and
the second is refused. A rewrite that drops a definition is sometimes a deliberate
refactor, and twice is enough to show it was not a slip.
"""

from __future__ import annotations

import pytest

from app.tools.repository import (
    RepositoryToolError,
    _what_a_file_defines,
    write_approved_artifact,
)

#: One run's shape, reduced to the definitions that disappeared.
WITH_THE_HANDLERS = """export function loadTasks() { return []; }
export function saveTasks(tasks) { return tasks; }
export function deleteTask(id) { return id; }
export function handleTaskActions(event) { return event; }
export function init() { return 1; }
"""

WITHOUT_THEM = """export function loadTasks() { return []; }
export function saveTasks(tasks) { return tasks; }
export function init() { return 1; }
"""


@pytest.fixture(autouse=True)
def a_clean_tally():
    from app.agents import stage_memory
    from app.tools import repository

    stage_memory.forget_everything()
    repository._LOSSES_OUTSIDE_A_RUN.clear()
    yield
    stage_memory.forget_everything()
    repository._LOSSES_OUTSIDE_A_RUN.clear()


@pytest.fixture
def a_project(tmp_path):
    (tmp_path / "todo-app").mkdir()
    write_approved_artifact(str(tmp_path), "todo-app/app.js", WITH_THE_HANDLERS)
    return tmp_path


def test_the_first_rewrite_that_drops_definitions_lands_and_names_them(a_project):
    """The first one is a note, not a refusal: a refactor must be possible."""
    result = write_approved_artifact(str(a_project), "todo-app/app.js", WITHOUT_THEM)

    note = result.get("note") or ""
    assert result["status"] == "written"
    assert "deleteTask" not in (a_project / "todo-app" / "app.js").read_text()
    assert "`deleteTask`" in note and "`handleTaskActions`" in note
    assert "another work order may own that code" in note


def test_a_second_such_rewrite_is_refused_with_a_targeted_change_offered_and_does_not_land(a_project):
    write_approved_artifact(str(a_project), "todo-app/app.js", WITHOUT_THEM)
    write_approved_artifact(str(a_project), "todo-app/app.js", WITH_THE_HANDLERS)

    with pytest.raises(RepositoryToolError) as raised:
        write_approved_artifact(str(a_project), "todo-app/app.js", WITHOUT_THEM)

    said = str(raised.value)
    assert "Refusing to write" in said and "`deleteTask`" in said
    assert "`edit_artifact`" in said and "structured response" in said
    assert "deleteTask" in (a_project / "todo-app" / "app.js").read_text()


@pytest.mark.parametrize("path, before, after", [
    ("todo-app/app.js", WITH_THE_HANDLERS, WITH_THE_HANDLERS + "export function editTask(id) { return id; }\n"),
    ("todo-app/app.js", WITH_THE_HANDLERS, "\n".join(reversed(WITH_THE_HANDLERS.strip().splitlines())) + "\n"),
    ("todo-app/app.js", None, WITHOUT_THEM),
    ("todo-app/app.js", "\n", WITHOUT_THEM),
    ("todo-app/NOTES.md", "# A\n\nsome text\n", "# B\n\nother text\n"),
    # Every test body has locals, so rewriting a suite would read as losing them: a test file is not guarded.
    ("todo-app/app.test.mjs", WITH_THE_HANDLERS, WITHOUT_THEM),
    ("todo-app/app.test.js", WITH_THE_HANDLERS, WITHOUT_THEM),
    ("todo-app/app.spec.ts", WITH_THE_HANDLERS, WITHOUT_THEM),
    ("todo-app/index.spec.mjs", WITH_THE_HANDLERS, WITHOUT_THEM),
    ("todo-app/tests/app.test.js", WITH_THE_HANDLERS, WITHOUT_THEM),
], ids=["adds", "reorders", "new file", "empty file filled", "prose", "app.test.mjs", "app.test.js", "app.spec.ts",
        "index.spec.mjs", "tests/app.test.js"])
def test_a_rewrite_that_loses_nothing_a_product_depends_on_is_silent(tmp_path, path, before, after):
    (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
    if before is not None:
        write_approved_artifact(str(tmp_path), path, before)

    result = write_approved_artifact(str(tmp_path), path, after)

    assert "removes" not in (result.get("note") or "")


def test_a_different_file_has_its_own_tally(a_project):
    """The count is per file, so one rewrite does not arm another file's refusal."""
    write_approved_artifact(str(a_project), "todo-app/app.js", WITHOUT_THEM)
    write_approved_artifact(str(a_project), "todo-app/other.js", WITH_THE_HANDLERS)

    result = write_approved_artifact(str(a_project), "todo-app/other.js", WITHOUT_THEM)

    assert result["status"] == "written"


@pytest.mark.parametrize("source,expected", [
    ("export function alpha() {}", "alpha"),
    ("async function beta() {}", "beta"),
    ("export const gamma = () => {};", "gamma"),
    ("let delta = 1;", "delta"),
    ("export class Epsilon {}", "Epsilon"),
    ("def zeta():\n    pass", "zeta"),
    ("pub fn eta() {}", "eta"),
    ("func theta() {}", "theta"),
    # Nested, deliberately: one run's lost handlers lived inside `init()`.
    ("function outer() {\n    function inner() {}\n}", "inner"),
])
def test_every_language_shape_is_a_definition(source, expected):
    assert expected in _what_a_file_defines(source)


def test_a_commented_out_definition_is_not_one():
    assert _what_a_file_defines("// function ghost() {}\n  // function ghost() {}\n") == set()


def test_the_note_names_the_writing_stage(a_project, monkeypatch):
    """In parallel mode "another work order" is more useful as a name."""
    from app.analysis import project_memory

    monkeypatch.setattr(project_memory, "who_changed", lambda root, path: "specialist_testing_4")

    result = write_approved_artifact(str(a_project), "todo-app/app.js", WITHOUT_THEM)

    assert "specialist_testing_4" in (result.get("note") or "")


def test_a_raising_memory_does_not_fail_the_write(a_project, monkeypatch):
    from app.analysis import project_memory

    def _boom(root, path):
        raise RuntimeError("no memory")

    monkeypatch.setattr(project_memory, "who_changed", _boom)

    assert write_approved_artifact(str(a_project), "todo-app/app.js", WITHOUT_THEM)["status"] == "written"


def test_a_test_file_is_never_refused_for_it(tmp_path):
    """Two rewrites of a suite must both land."""
    (tmp_path / "todo-app").mkdir()
    for content in (WITH_THE_HANDLERS, WITHOUT_THEM, WITH_THE_HANDLERS, WITHOUT_THEM):
        result = write_approved_artifact(str(tmp_path), "todo-app/app.test.mjs", content)

    assert result["status"] == "written"


def test_the_locals_that_caused_this_are_not_reported(tmp_path):
    """Measured: the guard's first firing told a stage rewriting `app.test.mjs` it was removing module-scope consts
    and locals inside test bodies - none of it an interface anything depends on."""
    (tmp_path / "todo-app").mkdir()
    suite = (
        "import { describe, it, after } from 'node:test';\n"
        "const __dirname = '.';\n"
        "const __filename = 'x';\n"
        "describe('a', () => {\n"
        "  it('b', () => { const exactTitle = 'x'; const longTitle = 'y'; });\n"
        "});\n"
    )
    write_approved_artifact(str(tmp_path), "todo-app/app.test.mjs", suite)

    result = write_approved_artifact(
        str(tmp_path), "todo-app/app.test.mjs", "import { describe, it } from 'node:test';\ndescribe('a', () => {});\n")

    note = result.get("note") or ""
    assert [name for name in ("__dirname", "__filename", "exactTitle", "longTitle") if name in note] == []
