"""Capability tests for numerals-lib (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden set does not check; it quotes that sentence.
Proven both ways by `scripts/bench/check_added_tests.py numerals-lib` (`capability-breaks.json`).
"""

from itertools import product

import pytest

_STANDARD = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
             (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))


def _standard(n: int) -> str:
    out = []
    for value, letters in _STANDARD:
        while n >= value:
            out.append(letters)
            n -= value
    return "".join(out)


def test_from_roman_returns_an_int(lib):
    """The hidden tests compare with ==, which a float or a numeric string object could pass.

    Brief: "`from_roman(text)` does the opposite and returns the number as an int."
    """
    for text in ("I", "XIV", "MCMXCIV", "mmmcmxcix"):
        assert type(lib.from_roman(text)) is int


def test_to_roman_writes_every_number_the_standard_way(lib):
    """A round trip passes a pair of functions that agree on a wrong form; here every number is held to the standard.

    Brief: "`to_roman(n)` takes a whole number from 1 to 3999 and returns its Roman numeral in capital letters,
    written the standard way"
    """
    assert [n for n in range(1, 4000) if lib.to_roman(n) != _standard(n)] == []


def test_four_in_a_row_inside_a_longer_numeral_is_refused(lib):
    """The hidden set refuses IIII, XXXX and CCCC alone; here the four stand inside a longer numeral.

    Brief: "a numeral never appears four times in a row (IIII is not 4)"
    """
    for text in ("VIIII", "XXXXV", "MCCCCX", "LXXXXI", "MMMMC"):
        with pytest.raises(ValueError):
            lib.from_roman(text)


def test_spaces_and_signs_around_a_numeral_are_refused(lib):
    """A reader that trims or skips what is not a numeral takes these.

    Brief: "Empty text, or any character that is not one of the seven letters, raises a ValueError"
    """
    for text in (" XIV", "XIV ", "X IV", "XIV\n", "-XIV", "+X", "X.IV"):
        with pytest.raises(ValueError):
            lib.from_roman(text)


def test_bytes_are_not_text(lib):
    """Brief: "and so does anything that is not text." """
    for value in (b"XIV", bytearray(b"X"), b"mcmxciv"):
        with pytest.raises(ValueError):
            lib.from_roman(value)


def test_every_short_string_is_read_only_in_the_form_to_roman_writes(lib):
    """Every string of one to four of the seven letters: read only when it is the form to_roman writes for its number.

    Brief: "It reads only numbers from 1 to 3999, and only the form to_roman writes"
    """
    wrongly_read = []
    for size in range(1, 5):
        for letters in product("IVXLCDM", repeat=size):
            text = "".join(letters)
            try:
                value = lib.from_roman(text)
            except ValueError:
                continue
            if not (type(value) is int and 1 <= value <= 3999 and _standard(value) == text):
                wrongly_read.append((text, value))
    assert wrongly_read == []
