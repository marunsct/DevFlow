"""Capability tests for csvsum-cli (combined plan 2026-12-22, item 6), written from brief.md's prose alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The summary is read exactly as for the hidden tests (`conftest.py`, the hidden set's file unchanged),
and the data keeps out what the brief leaves open (layout, key names, rounding, ties, whether an empty cell is a
value). Proven both ways by `scripts/bench/check_added_tests.py csvsum-cli` (`capability-breaks.json`).
"""

import json

from conftest import columns_of, rows_of, run, shows, stat, summary_json, write

# The most common value of each text column is neither its first value nor its last.
SALES = (
    "region,colour,units\n"
    "north,red,3\n"
    "south,blue,5\n"
    "south,blue,1\n"
    "east,green,4\n"
    "south,blue,2\n"
    "west,red,7\n"
    "north,yellow,6\n"
)

# A supplier's file: semicolons between the fields, and more commas inside the (quoted) product names than there are
# semicolons in the whole file.
SUPPLIER = (
    "sku;product;stock\n"
    'A-1;"Mug, large, blue, glazed";10\n'
    'A-2;"Mug, small";\n'
    'B-7;"Plate, flat, white, round, 24 cm, set of 6";25\n'
    'B-8;"Mug, large, blue, glazed";5\n'
)


def test_the_most_common_value_is_the_one_seen_most_not_the_first_or_last(tmp_path):
    """The hidden data's most common values are also each column's first value, so taking the first value passes it.

    Brief: "For any other column, how many different values it has and which value turns up most often."
    """
    columns = columns_of(summary_json(write(tmp_path, SALES)), ["region", "colour", "units"])
    assert stat(columns["region"], "most_common") == "south"
    assert stat(columns["colour"], "most_common") == "blue"
    assert stat(columns["region"], "distinct") == 4 and stat(columns["colour"], "distinct") == 4


def test_a_semicolon_file_with_commas_in_its_quoted_names_is_still_read_by_semicolons(tmp_path):
    """Counting the commas and the semicolons in the file picks the comma here; the header line, or the fields
    outside quotes, say semicolon.

    Brief: "Our supplier's files use semicolons instead of commas between the fields, and the tool should work that
    out by itself. Some of our product names have commas in them, inside quotes, and those must not split the column."
    """
    doc = summary_json(write(tmp_path, SUPPLIER))
    columns = columns_of(doc, ["sku", "product", "stock"])
    assert set(columns) == {"sku", "product", "stock"}, doc
    assert rows_of(doc, columns) == 4
    assert stat(columns["product"], "most_common") == "Mug, large, blue, glazed"
    assert stat(columns["product"], "distinct") == 3
    stock = columns["stock"]
    assert stat(stock, "empty") == 1 and stat(stock, "min") == 5 and stat(stock, "max") == 25
    assert abs(stat(stock, "total") - 40) < 0.01


def test_the_readable_summary_of_a_semicolon_file_shows_its_numbers(tmp_path):
    """The hidden tests read a semicolon file only as JSON; the readable summary is the same summary.

    Brief: "With `--json` it prints the same summary as JSON instead, so I can feed it to other scripts."
    """
    done = run(write(tmp_path, SUPPLIER))
    assert done.returncode == 0, done.stderr[-800:]
    for name in ("sku", "product", "stock"):
        assert name in done.stdout, name
    for value in (4, 5, 25, 40):  # rows; stock: smallest, largest, total
        assert shows(done.stdout, value), value
    assert "Mug, large, blue, glazed" in done.stdout


def test_json_asked_for_before_the_file_is_the_same_summary(tmp_path):
    """An option is an option wherever it stands: `csvsum --json file` is the JSON of `csvsum file --json`.

    Brief: "With `--json` it prints the same summary as JSON instead, so I can feed it to other scripts."
    """
    path = write(tmp_path, SALES)
    first, last = run("--json", path), run(path, "--json")
    assert first.returncode == 0, first.stderr[-800:]
    assert json.loads(first.stdout) == json.loads(last.stdout)


def test_a_folder_given_as_the_file_is_a_short_error(tmp_path):
    """A folder cannot be read as CSV; reading it raises in Python, which must not reach the person as a traceback.

    Brief: "If the file doesn't exist or can't be read as CSV, I want a short error message and a non-zero exit code
    so my scripts notice, not a Python traceback."
    """
    folder = tmp_path / "exports"
    folder.mkdir()
    for args in ((str(folder),), (str(folder), "--json")):
        done = run(*args)
        assert done.returncode != 0, args
        assert (done.stderr + done.stdout).strip(), "no message"
        assert "Traceback" not in done.stderr + done.stdout


def test_a_missing_file_asked_for_as_json_is_still_an_error(tmp_path):
    """Asked for JSON, a missing file still fails: a non-zero exit, a message, no traceback, and no summary printed
    as if the file were empty.

    Brief: "If the file doesn't exist or can't be read as CSV, I want a short error message and a non-zero exit code
    so my scripts notice, not a Python traceback."
    """
    done = run(str(tmp_path / "nope.csv"), "--json")
    assert done.returncode != 0
    assert (done.stderr + done.stdout).strip(), "no message"
    assert "Traceback" not in done.stderr + done.stdout
    try:
        printed = json.loads(done.stdout)
    except ValueError:
        printed = None
    assert rows_of(printed, {}) is None, done.stdout
