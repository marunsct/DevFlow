"""Quality tests for the recipescale-cli benchmark (held out, first contact): the brief's stated rules at their edges."""

from conftest import scaled


def test_quantities_are_rounded_to_two_decimal_places_not_cut_off(tmp_path):
    """'A new quantity is always printed as a plain number, rounded to two decimal places ... `0.67`'"""
    printed = scaled(tmp_path, ["serves 3", "1 egg", "200 g flour", "10 g yeast"], 2)
    assert printed[1:] == ["0.67 egg", "133.33 g flour", "6.67 g yeast"], printed


def test_quantities_are_printed_without_trailing_zeros(tmp_path):
    """'without trailing zeros: `300`, `4.5`, `2.25`'"""
    printed = scaled(tmp_path, ["serves 1", "1.25 cups stock", "1.5 tsp cumin", "0.25 l cream"], 2)
    assert printed[1:] == ["2.5 cups stock", "3 tsp cumin", "0.5 l cream"], printed


def test_a_recipe_scales_down_as_well_as_up(tmp_path):
    """'multiplied by the new number of people divided by the old one.'"""
    printed = scaled(tmp_path, ["serves 8", "400 g rice", "1 lemon", "3 eggs"], 2)
    assert printed == ["serves 2", "100 g rice", "0.25 lemon", "0.75 eggs"], printed


def test_everything_after_the_quantity_stays_exactly_as_written(tmp_path):
    """'Only the quantity at the start of a line changes; everything after it stays exactly as written, spaces and any
    other numbers included.'"""
    printed = scaled(tmp_path, ["serves 2", "2 cloves garlic, finely chopped (about 10 g)", "1  tbsp  olive oil",
                                "250 ml water at 40 degrees"], 4)
    assert printed[1:] == ["4 cloves garlic, finely chopped (about 10 g)", "2  tbsp  olive oil",
                           "500 ml water at 40 degrees"], printed
