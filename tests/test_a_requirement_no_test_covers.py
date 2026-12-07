"""A requirement the documents state and no test anywhere names.

Every test in a run is derived from the implementation, so a requirement never built has no failing test - it has
no test at all, and a green suite reports that with confidence. Measured on one run: a good, green Playwright suite of
14 tests, and `edit`, which that product never built, named in none of its four files.

The companion to `_a_required_action_nothing_implements`: not "does the product do it" but "would anything notice if
it stopped".
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _a_required_action_no_test_covers,
    _severity_of,
    _source_files,
)

INTAKE = """# Product Intake

## Acceptance criteria
- Users can add, edit, delete tasks
"""


def _problems(root):
    return _a_required_action_no_test_covers(_source_files(root), root)


@pytest.fixture
def project(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "product_intake.md").write_text(INTAKE)
    (tmp_path / "index.html").write_text(
        '<!doctype html><html><body><script src="app.js"></script></body></html>'
    )
    # A complete implementation: the point is that the *suite* is the gap.
    (tmp_path / "app.js").write_text(
        "function addTask(t) { return t; }\n"
        "function editTask(id) { return id; }\n"
        "function deleteTask(id) { return id; }\n"
    )
    return tmp_path


def test_a_requirement_with_no_test_is_reported(project):
    (project / "app.test.mjs").write_text(
        "import { test } from 'node:test';\n"
        "test('adds a task', () => {});\n"
        "test('deletes a task', () => {});\n"
    )

    problems = _problems(project)

    assert len(problems) == 1, problems
    assert "`edit`" in problems[0]
    assert "app.test.mjs" in problems[0]
    assert "a failing test is the only thing here that remembers" in problems[0]


@pytest.mark.parametrize(
    "suites",
    [
        {"app.test.mjs": "test('adds a task', () => {});\ntest('edits a task title', () => {});\n"
                         "test('deletes a task', () => {});\n"},
        {"app.test.mjs": "test('adds', () => {});\ntest('renames a task', () => {});\ntest('deletes', () => {});\n"},
        {"app.test.mjs": "test('adds', () => {});\ntest('deletes', () => {});\n",
         "app.pw.spec.ts": "test('renames a task inline', async ({ page }) => {});\n"},
    ],
    ids=["named", "a-synonym", "in-a-browser-test"],
)
def test_a_covered_requirement_is_silent(project, suites):
    """One run kept its coverage in a Playwright spec; a synonym (`rename`) counts as the action."""
    for name, text in suites.items():
        (project / name).write_text("import { test } from 'node:test';\n" + text)
    assert _problems(project) == []


def test_a_project_with_no_tests_is_left_to_the_other_checks(project):
    """A suite that does not exist is a different finding, already made."""
    assert _problems(project) == []


def test_a_method_of_the_same_name_is_not_coverage(project):
    """`tasks.filter(...)` taught this lesson once already."""
    (project / "app.test.mjs").write_text(
        "import { test } from 'node:test';\n"
        "test('adds', () => {});\ntest('deletes', () => {});\n"
        "const kept = tasks.edit;\n"  # member access, not a test of editing
    )
    problems = _problems(project)
    assert len(problems) == 1 and "`edit`" in problems[0]


def test_it_blocks_rather_than_reading_as_untidy(project):
    (project / "app.test.mjs").write_text("import { test } from 'node:test';\ntest('adds', () => {});\n"
                                          "test('deletes', () => {});\n")

    [problem] = _problems(project)

    assert _severity_of(problem) == "BREAKS"
