"""Hidden acceptance tests for the recipescale-cli benchmark (held out, first contact), written from brief.md alone.

The brief names the command, `--serves`, `--json`, the JSON's keys and the printed lines; `conftest.py` runs it.
"""

from conftest import a_short_error, run, scaled, scaled_json, write


def test_whole_quantities_are_multiplied(tmp_path):
    printed = scaled(tmp_path, ["serves 2", "200 g flour", "3 eggs"], 4)
    assert printed[1:] == ["400 g flour", "6 eggs"], printed


def test_the_first_line_says_the_new_number_of_people(tmp_path):
    printed = scaled(tmp_path, ["serves 4", "200 g flour"], 6)
    assert printed[0] == "serves 6", printed


def test_decimal_results_are_printed_as_plain_numbers(tmp_path):
    printed = scaled(tmp_path, ["serves 4", "200 g flour", "1.5 tsp salt", "3 eggs"], 6)
    assert printed == ["serves 6", "300 g flour", "2.25 tsp salt", "4.5 eggs"], printed


def test_fractions_are_scaled_and_printed_as_numbers(tmp_path):
    printed = scaled(tmp_path, ["serves 2", "1/2 cup milk", "3/4 cup sugar"], 4)
    assert printed[1:] == ["1 cup milk", "1.5 cup sugar"], printed


def test_lines_without_a_quantity_are_printed_unchanged_in_their_place(tmp_path):
    printed = scaled(tmp_path, ["serves 2", "a pinch of nutmeg", "100 g butter", "salt to taste"], 4)
    assert printed[1:] == ["a pinch of nutmeg", "200 g butter", "salt to taste"], printed


def test_json_gives_the_new_number_of_people_and_the_ingredient_lines(tmp_path):
    found = scaled_json(tmp_path, ["serves 4", "200 g flour", "a pinch of nutmeg", "2 eggs"], 8)
    assert found["serves"] == 8, found
    assert found["lines"] == ["400 g flour", "a pinch of nutmeg", "4 eggs"], found


def test_a_file_without_a_serves_line_of_one_or_more_is_a_short_error(tmp_path):
    for first in ("200 g flour", "serves 0", "serves many"):
        done = run(write(tmp_path, [first, "3 eggs"]), "--serves", "4", cwd=tmp_path)
        assert a_short_error(done), (first, done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_a_serves_option_that_is_not_a_whole_number_of_one_or_more_is_a_short_error(tmp_path):
    recipe = write(tmp_path, ["serves 4", "200 g flour"])
    for value in ("0", "-2", "2.5", "many"):
        done = run(recipe, "--serves", value, cwd=tmp_path)
        assert a_short_error(done), (value, done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_a_missing_file_is_a_short_error(tmp_path):
    done = run(str(tmp_path / "no-such-recipe.txt"), "--serves", "4", cwd=tmp_path)
    assert a_short_error(done), (done.returncode, done.stderr[-300:], done.stdout[-200:])
