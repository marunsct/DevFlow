"""The schema check raises only a field the specification really gives a record and the product really lacks (M2.3).

Measured on two runs: a constructor's call in a record's example was read as a field, and a fixer added a meaningless
one; and a field answered under its own name from a column named otherwise was called missing, its fix breaking three
unit tests before it was undone.
"""
from __future__ import annotations

import pytest

from app.analysis import schema_conformance as sc

A_SHOP = ("- Shop. Fields: `by_day: dict[int, DaySchedule]` (one entry a weekday), `holidays: frozenset[date] = frozenset()`. "
          "Example: `Shop({0: DaySchedule((Interval(time(9, 0), time(17, 0)),))})`.")


def _fields(line: str) -> list[str]:
    return [field.name for record in sc.records_in([line]) for field in record.fields]


def test_a_call_in_an_example_is_no_field_and_a_marked_pair_is_read_whole() -> None:
    assert _fields(A_SHOP.replace("- Shop.", "- Shop:")) == ["by_day", "holidays"]


def test_a_capitalised_field_with_its_type_in_brackets_is_still_a_field() -> None:
    assert _fields("- Item: An entry with Id (integer, unique), Title (string) and Done (boolean).") == [
        "Id", "Title", "Done"]


def _missing(tmp_path, source: str) -> tuple[str, ...]:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "store.py").write_text(
        'TABLE = """CREATE TABLE IF NOT EXISTS expenses (\n  id INTEGER PRIMARY KEY,\n  amount INTEGER,\n  date_spent TEXT\n)"""\n\n'
        "def answer(row):\n" + source)
    records = sc.records_in(["- Expense: id (int), amount (int), date (string, required)."])
    return tuple(name for d in sc.compare(tmp_path, records).differences for name in d.missing)


@pytest.mark.parametrize("source", [
    '    return {"id": row["id"], "date": row["date_spent"]}\n',
    "    return dict(id=row.id, date=row.date_spent)\n",
    '    return ask("SELECT id, date_spent AS date FROM expenses")\n',
], ids=["a-key", "a-name", "a-query"])
def test_a_field_answered_from_a_column_of_another_name_is_not_missing(tmp_path, source) -> None:
    assert _missing(tmp_path, source) == ()


@pytest.mark.parametrize("source", [
    '    return {"id": row["id"]}\n',
    # The record's own other field, and a value from nowhere in its table, are no column of it.
    '    return {"date": row["amount"]}\n',
    '    return {"date": today()}\n',
], ids=["never-answered", "another-field", "from-no-column"])
def test_a_field_no_column_gives_is_still_missing(tmp_path, source) -> None:
    assert _missing(tmp_path, source) == ("date",)
