"""`saveEdit` is a product that can edit, and the matcher could not see it.

Measured on one run: the product implemented inline editing in full (`saveEdit()`, `cancelEdit()`, a double-click
handler, `updateTask(id, { title })` underneath). Not one name *started* with `edit`, so a matcher anchored to the
start of an identifier reported the product as having no way to edit, and the finding reached the milestone reviewer
as blocking.
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import _names_the_action

EDIT = ("edit", "rename")

#: The exact lines from the measured run's `app.js`.
THE_MEASURED_PRODUCT = """
  // Wire double-click on .task-title -> inline editing
  function cancelEdit() { input.replaceWith(span); }
  function saveEdit() {
    const newTasks = taskLogic.updateTask(id, { title: newValue }, tasks);
  }
  input.addEventListener('blur', saveEdit);
"""


@pytest.mark.parametrize("line", [
    "export function editTask(id, title) {}",
    "    function saveEdit() {",
    "    function cancelEdit() {",
    "btn.addEventListener('click', handleEditClick)",
    '<button class="edit-btn">',
    "def edit_task(id):",
    THE_MEASURED_PRODUCT,
], ids=["starts-with-it", "camel-case-save", "camel-case-cancel", "camel-case-inside", "hyphen", "underscore",
        "the-measured-product"])
def test_a_name_holding_the_action_as_a_word_counts(line):
    assert _names_the_action(line, EDIT)


@pytest.mark.parametrize("line, actions", [
    # `credit` holds `edit` after a lowercase letter: no camelCase boundary.
    ("const credit = balance - spent;", EDIT),
    ("function discredit(x) {}", EDIT),
    # A comment about editing is not a feature, and `editor` is a person or a textarea.
    ("// Wire double-click on .task-title", EDIT),
    ("  // inline editing goes here", EDIT),
    ("const editor = document.querySelector('x');", EDIT),
    # `Array.prototype.filter` vouched for three dead controls once already.
    ("const open = tasks.filter(t => !t.done);", ("filter",)),
    ("arr.filter(x => x)", ("filter",)),
    # `persistedItems` and `completedItems` hold `edIt`; only the capitalised word `Edit` is a boundary (two runs).
    ("const persistedItems = load();", EDIT),
    ("const completedItems = all.filter(t => t.done);", EDIT),
    ("let editedItems = 0;", EDIT),
], ids=["credit", "discredit", "comment", "editing-comment", "editor", "built-in-filter", "method-call",
        "persisted", "completed", "edited"])
def test_a_name_that_merely_contains_it_does_not(line, actions):
    assert not _names_the_action(line, actions)


@pytest.mark.parametrize("line", ["test('edits a task', ...)", "test('saveEdits the title', ...)"])
def test_the_inflected_form_counts_for_a_test_s_name(line):
    """A test is named for what it does: "edits a task"."""
    assert _names_the_action(line, EDIT, inflected=True)
