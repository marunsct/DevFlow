"""A run may defer a requirement. It may not define one out of existence.

Measured on one run: the brief states "Users can add, edit, delete tasks"; the run's specification recorded "'Edit'
refers to toggling completion status. Inline text editing is deferred." From there its documents never named edit,
every check read the restatement and agreed with it, and the run completed with no way to edit - as did three others.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.analysis.integration_checks import (
    _a_required_action_nothing_implements,
    _a_required_action_no_test_covers,
    _actions_the_brief_requires,
    _source_files,
    summarise_integration,
)

BRIEF = """# Product Brief: Simple To-Do List App

## Acceptance Criteria
- Users can add, edit, delete tasks
- Tasks persist between page refreshes
"""

#: The run's restatement, with `edit` reinterpreted away - one run's shape.
RESTATED = """# Product Intake

## Acceptance Criteria
- A user can create a task, complete it and delete it

## Decisions
- Q3: 'Edit' refers to toggling completion status; inline text editing is deferred.
"""

APP = """
export function addTask(title) { return { title }; }
export function toggleTask(id) { return id; }
export function deleteTask(id) { return id; }
"""

SUITE = """
import { test } from 'node:test';
test('adds', () => {});
test('toggles', () => {});
test('deletes', () => {});
"""


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "product_intake.md").write_text(RESTATED, encoding="utf-8")
    (tmp_path / "app.js").write_text(APP, encoding="utf-8")
    (tmp_path / "app.test.mjs").write_text(SUITE, encoding="utf-8")
    (tmp_path / "index.html").write_text(
        '<!doctype html><html><body><script type="module" src="app.js"></script></body></html>',
        encoding="utf-8",
    )
    return tmp_path


def test_the_brief_states_what_the_operator_asked_for() -> None:
    assert sorted(_actions_the_brief_requires(BRIEF)) == ["add", "delete", "edit"]


def test_with_the_brief_the_redefinition_is_a_finding_quoting_the_brief_and_the_run_s_record(workspace: Path) -> None:
    """Without the brief no check sees it: every check reads the run's restatement. The finding quotes the brief,
    where the requirement is (the documents are where it is not), and names the run's recorded reason rather than
    ignoring it: the decision was real, the authority is what is missing."""
    problems = _a_required_action_nothing_implements(_source_files(workspace), workspace, BRIEF)

    assert len(problems) == 1, problems
    assert "`edit`" in problems[0] and "no longer ask for it" in problems[0]
    assert "Users can add, edit, delete tasks" in problems[0]
    assert "Restating a brief is not the same as changing it" in problems[0]
    assert "put the descope to the operator" in problems[0]
    assert "The run recorded why" in problems[0]


def test_a_product_that_built_it_is_silent(workspace: Path) -> None:
    (workspace / "app.js").write_text(APP + "\nexport function editTask(id, t) {}\n", encoding="utf-8")

    assert _a_required_action_nothing_implements(
        _source_files(workspace), workspace, BRIEF
    ) == []


def test_the_test_check_reads_the_brief_too(workspace: Path) -> None:
    (workspace / "app.js").write_text(APP + "\nexport function editTask(id, t) {}\n", encoding="utf-8")

    problems = _a_required_action_no_test_covers(
        _source_files(workspace), workspace, BRIEF
    )

    assert len(problems) == 1, problems
    assert "`edit`" in problems[0]
    assert "the brief requires" in problems[0]


def test_an_action_the_documents_keep_is_still_attributed_to_them(workspace: Path) -> None:
    (workspace / "docs" / "product_intake.md").write_text(
        "## Acceptance Criteria\n- Users can add, edit and delete tasks\n", encoding="utf-8"
    )
    (workspace / "app.js").write_text(APP + "\nexport function editTask(id, t) {}\n", encoding="utf-8")

    problem = _a_required_action_no_test_covers(
        _source_files(workspace), workspace, BRIEF
    )[0]

    assert "this project's own documents require" in problem


def test_the_summary_carries_it_through(workspace: Path) -> None:
    assert "`edit`" in summarise_integration(str(workspace), None, BRIEF)
