"""A table listed after a record in the domain model is no field of that record (LF.2611).

Measured on a shop service: `OrderLine` listed its fields on its own line as columns, a form the reader does not know,
and the next bullet was the table of applied migrations. The round raised "OrderLine lacks field(s) schema_migrations",
a defect nothing could rightly close.
"""
from __future__ import annotations

import pytest

from app.analysis.schema_conformance import records_in

LINE = ("- `OrderLine` (table `order_lines`) — one line of an order. Fields: `id` INTEGER PRIMARY KEY; `order_id` INTEGER "
        "NOT NULL REFERENCES orders(id); `quantity` INTEGER NOT NULL.")
ANOTHER_TABLE = "- `applied_changes` (table) — `version` TEXT PRIMARY KEY, `applied_at` TEXT NOT NULL."


def _named(lines: list[str]) -> set[str]:
    return {field.name for record in records_in(lines) for field in record.fields}


@pytest.mark.parametrize("lines", [
    [LINE, ANOTHER_TABLE],
    [LINE, "- `applied_changes`: the versions applied so far, one row each."],
    ["- `OrderLine`: one line of an order.", ANOTHER_TABLE],
], ids=["both", "the record lists its own fields", "the bullet is a table"])
def test_a_table_after_a_record_is_not_read_as_its_field(lines):
    assert "applied_changes" not in _named(lines)


def test_the_bullets_after_a_record_that_lists_no_field_itself_are_still_its_fields():
    assert _named(["- `Note`: a note of one person.", "- `id`: integer, the key.", "- `title`: string, required."]) == {
        "id", "title"}
