"""A bulleted list a model sent as one list entry is read as its entries, and each is bulleted once.

Measured on one run: the intake's first success measure was four bulleted
lines in one string. The sprint plan's coverage checklist numbered them as one
measure, the plan was handed back for it, and the document rendered "- - ...".
Another run's specification rendered every interface-design item as "- - Layout: ...": the model began each item
with "- ", and the renderer added its own.
"""

from __future__ import annotations

import pytest

from app.agents.artifact_document import _value_lines
from app.agents.list_items import one_item_each
from app.agents.product_manager import ProductManagerOutput
from app.agents.success_measures import capabilities_never_named

FOUR_IN_ONE = (
    "- Tasks can be added, edited, deleted, and marked complete within the UI.\n"
    "- Data persists after page reload.\n"
    "- Filter buttons correctly display subsets of tasks.\n"
    "- App layout remains usable on mobile and desktop screens."
)
PROSE = "Users need a simple way to track tasks.\nThey also want it to persist."
PLAIN = ["Add a task", "3 retries are allowed", "re-open a task - optional"]


@pytest.mark.parametrize("given, expected", [
    pytest.param([FOUR_IN_ONE, "Users can add, edit, delete tasks"], [
        "Tasks can be added, edited, deleted, and marked complete within the UI.",
        "Data persists after page reload.",
        "Filter buttons correctly display subsets of tasks.",
        "App layout remains usable on mobile and desktop screens.",
        "Users can add, edit, delete tasks",
    ], id="a bulleted list in one entry is split"),
    pytest.param(["1. Open app\n2. Add task\n3) Delete task"], ["Open app", "Add task", "Delete task"],
                 id="a numbered list in one entry is split"),
    pytest.param(["- Responsive layout", "* Filters"], ["Responsive layout", "Filters"],
                 id="a marker on a single entry is removed"),
    pytest.param([PROSE], [PROSE], id="prose with a line break is left whole"),
    pytest.param(["- Core features\nand whatever else fits"], ["- Core features\nand whatever else fits"],
                 id="an entry that only starts like a list is left whole"),
    pytest.param(PLAIN, PLAIN, id="ordinary entries are untouched"),
    pytest.param("not a list", "not a list", id="a value that is not a list is untouched"),
    pytest.param([1, 2], [1, 2], id="entries that are not text are untouched"),
])
def test_a_list_in_one_entry_is_its_entries_and_anything_else_is_kept(given, expected) -> None:
    assert one_item_each(given) == expected


def test_the_intake_s_fields_are_read_that_way() -> None:
    intake = ProductManagerOutput(product_name="App", success_measures=[FOUR_IN_ONE])

    assert len(intake.success_measures) == 4
    assert intake.success_measures[1] == "Data persists after page reload."


def test_added_is_named_by_add() -> None:
    """A plan saying "add form" and "add/edit/delete" delivers "added"."""
    plan = "Render UI: add form, task list items with edit/delete/complete toggle buttons"

    assert capabilities_never_named(plan, ["Tasks can be added, edited, and deleted."]) == {}


def test_an_item_s_own_bullet_is_not_doubled_and_a_leading_minus_that_is_no_bullet_stays() -> None:
    assert _value_lines(["- Layout: form above the list", "* Spacing: 8px", "• Palette: two colours", "-1 is first"]) == [
        "- Layout: form above the list", "- Spacing: 8px", "- Palette: two colours", "- -1 is first",
    ]
