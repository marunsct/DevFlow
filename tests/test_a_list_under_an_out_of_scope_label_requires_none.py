"""A bulleted list under a label that names what is left out requires none of its actions.

Measured on one run, delivered with every hidden test passing but held as "the brief is not delivered": the sprint plan
had an acceptance section, then a bold label "Out of scope:" over a bullet listing authentication, link editing,
search/filter/pagination, expiry and the like. The label is not a heading, so the acceptance section never closed and
the bullet was read as a criterion that requires `search` and `filter`.
"""

from __future__ import annotations

from app.analysis.integration_checks import _actions_required_in

PLAN = (
    "## Acceptance criteria\n"
    "- A user can create, list and delete links.\n"
    "\n"
    "**Out of scope:**\n"
    "- Authentication, link editing, search/filter/pagination/ordering options, expiry/TTL.\n"
    "- Any change to the start script.\n"
)


def test_a_list_under_an_out_of_scope_label_requires_none_of_its_actions():
    found = _actions_required_in(PLAN, {})

    assert "search" not in found and "filter" not in found
    assert {"create", "delete"} <= set(found)


def test_a_plain_label_with_a_colon_names_the_exclusion_too():
    text = "## Acceptance criteria\n- A user can add and delete notes.\n\nNon-goals:\n- sort, search and export.\n"

    found = _actions_required_in(text, {})

    assert "search" not in found and "sort" not in found and "add" in found


def test_a_later_label_or_heading_requires_again():
    text = (
        "## Acceptance criteria\n"
        "**Out of scope:**\n- search and filter.\n"
        "**Acceptance:**\n- A user can add, edit and delete notes.\n"
    )

    assert {"add", "edit", "delete"} <= set(_actions_required_in(text, {}))
