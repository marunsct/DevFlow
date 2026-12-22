"""Hidden acceptance tests for the numerals-lib benchmark (held out, first contact), written from brief.md alone."""

import pytest

TABLE = {1: "I", 4: "IV", 9: "IX", 14: "XIV", 40: "XL", 90: "XC", 400: "CD", 900: "CM", 1994: "MCMXCIV",
         2024: "MMXXIV", 3999: "MMMCMXCIX"}


def test_to_roman_writes_the_standard_forms(lib):
    assert {n: lib.to_roman(n) for n in TABLE} == TABLE


def test_from_roman_reads_them_back(lib):
    assert {text: lib.from_roman(text) for text in TABLE.values()} == {text: n for n, text in TABLE.items()}


def test_every_number_from_1_to_3999_survives_a_round_trip(lib):
    assert [n for n in range(1, 4000) if lib.from_roman(lib.to_roman(n)) != n] == []


def test_zero_and_negative_numbers_raise_value_error(lib):
    for n in (0, -1, -40):
        with pytest.raises(ValueError):
            lib.to_roman(n)


def test_numbers_past_3999_raise_value_error(lib):
    for n in (4000, 4001, 10000):
        with pytest.raises(ValueError):
            lib.to_roman(n)


def test_lower_and_mixed_case_numerals_are_read(lib):
    assert lib.from_roman("mcmxciv") == 1994
    assert lib.from_roman("xiv") == 14
    assert lib.from_roman("MmXxIv") == 2024


def test_four_of_a_kind_is_not_a_numeral(lib):
    for text in ("IIII", "XXXX", "CCCC"):
        with pytest.raises(ValueError):
            lib.from_roman(text)


def test_characters_that_are_not_numerals_raise_value_error(lib):
    for text in ("ABC", "X1", "12", "XIZ"):
        with pytest.raises(ValueError):
            lib.from_roman(text)
