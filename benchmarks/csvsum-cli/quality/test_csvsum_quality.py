"""Quality tests for the csvsum-cli benchmark (held out): the brief held to its edges, scored apart from the hidden
tests. The summary is read as for the hidden tests (`conftest.py`)."""

from conftest import columns_of, rows_of, run, stat, summary_json, write


def test_a_file_with_only_a_header_has_no_rows(tmp_path):
    doc = summary_json(write(tmp_path, "name,amount\n"))
    assert rows_of(doc, columns_of(doc, ["name", "amount"])) == 0


def test_a_file_that_is_not_csv_is_a_short_error(tmp_path):
    done = run(write(tmp_path, b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\xff\xfe\x00\x10", "picture.csv"))
    assert done.returncode != 0
    assert "Traceback" not in done.stderr + done.stdout


def test_a_spreadsheet_s_byte_order_mark_is_not_part_of_the_first_column(tmp_path):
    doc = summary_json(write(tmp_path, "﻿name,amount\nTea,3\nMug,4\n"))
    columns = columns_of(doc, ["name", "amount"])
    assert set(columns) == {"name", "amount"}, doc
    assert stat(columns["amount"], "total") == 7


def test_text_in_any_script_is_kept_as_written(tmp_path):
    doc = summary_json(write(tmp_path, "item\nCafé ☕\n日本茶\nCafé ☕\n"))
    assert stat(columns_of(doc, ["item"])["item"], "most_common") == "Café ☕"


def test_negative_and_decimal_numbers_are_numbers(tmp_path):
    doc = summary_json(write(tmp_path, "label,change\na,-3.5\nb,2\nc,10.25\n"))
    change = columns_of(doc, ["label", "change"])["change"]
    assert stat(change, "min") == -3.5 and stat(change, "max") == 10.25


def test_a_quoted_cell_over_two_lines_is_one_row(tmp_path):
    doc = summary_json(write(tmp_path, 'product,note\nMug,"fragile,\nwrap twice"\nTea,\n'))
    columns = columns_of(doc, ["product", "note"])
    assert rows_of(doc, columns) == 2 and stat(columns["note"], "empty") == 1
