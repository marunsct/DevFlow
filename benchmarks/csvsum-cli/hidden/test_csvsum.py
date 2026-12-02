"""Hidden acceptance tests for the csvsum-cli benchmark (held out), written from brief.md's prose alone.

The brief gives the command (`python -m csvsum <file>`) and the `--json` option; `conftest.py` reads the summary in any
of the usual shapes. Values on which the brief leaves a choice open (whether an empty cell is a different value, ties,
rounding) are kept out of the data.
"""

import json

from conftest import (SHOP, SHOP_COLUMNS, SUPPLIER, SUPPLIER_COLUMNS, columns_of, rows_of, run, shows, stat,
                      summary_json, write)


def test_the_readable_summary_names_every_column_and_the_rows(tmp_path):
    done = run(write(tmp_path, SHOP))
    assert done.returncode == 0, done.stderr[-800:]
    for name in SHOP_COLUMNS:
        assert name in done.stdout, name
    assert shows(done.stdout, 6)


def test_the_readable_summary_is_not_the_json(tmp_path):
    path = write(tmp_path, SHOP)
    plain, as_json = run(path), run(path, "--json")
    assert plain.returncode == 0 and as_json.returncode == 0
    json.loads(as_json.stdout)
    try:
        parsed = json.loads(plain.stdout)
    except ValueError:
        parsed = None
    assert not isinstance(parsed, (dict, list)), "the default output is JSON, not a readable summary"


def test_the_readable_summary_shows_the_numbers_and_the_most_common_value(tmp_path):
    done = run(write(tmp_path, SHOP))
    assert done.returncode == 0, done.stderr[-800:]
    for value in (6.5, 12.5, 60, 10):  # price: smallest, largest, total, average
        assert shows(done.stdout, value), value
    assert "Mug, large" in done.stdout


def test_json_gives_the_number_of_rows_without_the_header(tmp_path):
    doc = summary_json(write(tmp_path, SHOP))
    columns = columns_of(doc, SHOP_COLUMNS)
    assert set(columns) == set(SHOP_COLUMNS), doc
    assert rows_of(doc, columns) == 6


def test_json_gives_a_number_column_s_smallest_largest_total_and_average(tmp_path):
    price = columns_of(summary_json(write(tmp_path, SHOP)), SHOP_COLUMNS)["price"]
    assert stat(price, "min") == 6.5 and stat(price, "max") == 12.5
    assert abs(stat(price, "total") - 60.0) < 0.01 and abs(stat(price, "average") - 10.0) < 0.01


def test_empty_cells_are_counted_and_left_out_of_the_numbers(tmp_path):
    columns = columns_of(summary_json(write(tmp_path, SHOP)), SHOP_COLUMNS)
    quantity = columns["quantity"]
    assert stat(quantity, "empty") == 1 and stat(columns["country"], "empty") == 1
    assert stat(columns["price"], "empty") == 0
    assert stat(quantity, "min") == 1 and stat(quantity, "max") == 5
    assert abs(stat(quantity, "total") - 15) < 0.01 and abs(stat(quantity, "average") - 3.0) < 0.01


def test_json_gives_a_text_column_s_different_values_and_the_most_common(tmp_path):
    columns = columns_of(summary_json(write(tmp_path, SHOP)), SHOP_COLUMNS)
    assert stat(columns["product"], "distinct") == 3
    assert stat(columns["product"], "most_common") == "Mug, large"
    assert stat(columns["country"], "most_common") == "NL"


def test_a_semicolon_file_is_read_without_being_told(tmp_path):
    doc = summary_json(write(tmp_path, SUPPLIER))
    columns = columns_of(doc, SUPPLIER_COLUMNS)
    assert set(columns) == set(SUPPLIER_COLUMNS), doc
    assert rows_of(doc, columns) == 3
    stock = columns["stock"]
    assert stat(stock, "empty") == 1 and stat(stock, "min") == 10 and stat(stock, "max") == 25
    assert abs(stat(stock, "total") - 35) < 0.01 and abs(stat(stock, "average") - 17.5) < 0.01
    assert stat(columns["supplier"], "most_common") == "Acme" and stat(columns["supplier"], "distinct") == 2


def test_a_missing_file_is_a_short_error_and_a_failing_exit(tmp_path):
    done = run(str(tmp_path / "nope.csv"))
    assert done.returncode != 0
    assert (done.stderr + done.stdout).strip(), "no message"
    assert "Traceback" not in done.stderr + done.stdout
