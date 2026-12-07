"""The sprint summary must describe the sprint it is named after.

Two faults, both measured live on one run's `sprint_1_summary.md`. Its header carried the *third* milestone plan's
goal - a milestone plan is re-stored on every revision, so a sprint sent back was summarised under whichever goal the
last revision restated, here sprint 2's. And two of three "Features Implemented" bullets named no file and no change
("Create the following changes in two files:"): each was the first line of a work order, and a line ending in a colon
announces a list rather than naming anything.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agents.sprint_summary import LONGEST_FEATURE_LINE, _one_line

#: The work order that produced the empty bullet, in the shape the lead wrote it.
A_PREAMBLE = (
    "Create the following changes in two files:\n"
    "\n"
    "1. index.html - Update CSP meta tag only (line 7):\n"
    "   Change content attribute to add upgrade-insecure-requests.\n"
)


def test_a_line_that_only_announces_a_list_is_not_the_feature() -> None:
    line = _one_line(A_PREAMBLE)

    assert line != "Create the following changes in two files:" and "index.html" in line


@pytest.mark.parametrize("text, line", [
    ("Create the following changes:", "Create the following changes:"),
    ("Add a filter for completed items.", "Add a filter for completed items."),
], ids=["a preamble with nothing after it", "an ordinary first line"])
def test_a_line_with_nothing_to_join_is_left_alone(text, line) -> None:
    assert _one_line(text) == line


def test_a_colon_line_that_does_name_something_keeps_it() -> None:
    assert _one_line("Wire filter buttons in init():\n   Read data-filter.").startswith("Wire filter buttons in init():")


def test_the_joined_line_still_obeys_the_length_rules() -> None:
    line = _one_line("Do these things:\n" + "and a much longer clause " * 20)

    assert len(line) <= LONGEST_FEATURE_LINE + 2 and "\n" not in line


def _summary(tmp_path, sprint_plan) -> str:
    from app.graph import workflow

    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "current_sprint_index": 0,
        "sprint_plan": sprint_plan,
        "milestone_plan": SimpleNamespace(delegated_tasks=[],
                                          selected_sprint_goal="Wire filter button functionality and inline edit UI."),
    }
    workflow._record_sprint_summary(state, "Completed")
    return (tmp_path / "docs" / "sprint_1_summary.md").read_text()


def test_a_revised_milestone_does_not_rename_the_sprint(tmp_path) -> None:
    """A sprint sent back for revision is summarised under its own goal."""
    document = _summary(tmp_path, SimpleNamespace(sprints=[
        SimpleNamespace(goal="Users can add, toggle and delete items that persist.", in_scope=["Build the page"]),
        SimpleNamespace(goal="Wire filter buttons and inline edit.", in_scope=["Filters"]),
    ]))

    assert "**Goal:** Users can add, toggle and delete items that persist." in document
    assert "Wire filter button" not in document


def test_with_no_sprint_plan_the_milestone_s_goal_names_it(tmp_path) -> None:
    assert "**Goal:** Wire filter button functionality and inline edit UI." in _summary(tmp_path, None)
