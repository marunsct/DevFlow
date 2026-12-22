"""Hidden acceptance tests for the splitbill-cli benchmark (held out, first contact), written from brief.md alone.

The brief names the command, `--json`, the JSON's shape and the file format; `conftest.py` finds and runs the program.
"""

import json
import re

from conftest import balances, refused, run, same, write

EXAMPLE = ["people: anna ben cara", "# first weekend", "anna 60 dinner on the first night",
           "ben 30.50 taxi from the station | ben, cara"]


def test_json_gives_the_balances_of_the_brief_s_example(tmp_path):
    found = balances(tmp_path, EXAMPLE)
    assert same(found, {"anna": 40, "ben": -4.75, "cara": -35.25}), found


def test_a_payment_is_shared_equally_by_everyone(tmp_path):
    found = balances(tmp_path, ["people: anna ben cara dev", "anna 80 groceries for the week"])
    assert same(found, {"anna": 60, "ben": -20, "cara": -20, "dev": -20}), found


def test_a_payment_with_a_list_is_shared_only_by_those_named_even_without_the_payer(tmp_path):
    found = balances(tmp_path, ["people: anna ben cara", "anna 50 concert tickets | ben, cara"])
    assert same(found, {"anna": 50, "ben": -25, "cara": -25}), found


def test_everyone_on_the_people_line_is_listed_even_at_zero(tmp_path):
    found = balances(tmp_path, ["people: anna ben cara dev", "anna 30 ferry | anna, ben"])
    assert same(found, {"anna": 15, "ben": -15, "cara": 0, "dev": 0}), found


def test_empty_lines_and_lines_starting_with_a_hash_are_skipped(tmp_path):
    found = balances(tmp_path, ["people: anna ben", "", "# anna 1000 a joke, not a payment", "ben 20 bread", "",
                                "#", "anna 10 milk"])
    assert same(found, {"anna": -5, "ben": 5}), found


def test_the_readable_report_shows_everyone_with_their_balance(tmp_path):
    done = run(write(tmp_path, EXAMPLE), cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    try:
        parsed = json.loads(done.stdout)
    except ValueError:
        parsed = None
    assert not isinstance(parsed, (dict, list)), "the default report is JSON, not one to read"
    lines = done.stdout.splitlines()
    for name, amount in (("anna", 40), ("ben", 4.75), ("cara", 35.25)):
        holding = [text for text in lines if re.search(rf"(?i)\b{name}\b", text)]
        numbers = [abs(float(n)) for text in holding for n in re.findall(r"\d+(?:\.\d+)?", text)]
        assert any(abs(n - amount) < 0.006 for n in numbers), (name, done.stdout)


def test_a_payer_not_on_the_people_line_is_refused_naming_the_line(tmp_path):
    done = run(write(tmp_path, ["people: anna ben", "anna 10 coffee", "zoe 12 snacks"]), cwd=tmp_path)
    assert refused(done, 3), (done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_an_amount_that_is_not_a_number_is_refused_naming_the_line(tmp_path):
    done = run(write(tmp_path, ["people: anna ben", "# day two", "anna 10 coffee", "ben ten pizza"]), cwd=tmp_path)
    assert refused(done, 4), (done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_a_file_whose_first_line_is_not_a_people_line_is_refused(tmp_path):
    done = run(write(tmp_path, ["anna 10 coffee", "ben 12 snacks"]), cwd=tmp_path)
    assert refused(done), (done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_a_missing_file_is_refused(tmp_path):
    done = run(str(tmp_path / "no-such-trip.txt"), cwd=tmp_path)
    assert refused(done), (done.returncode, done.stderr[-300:], done.stdout[-200:])
