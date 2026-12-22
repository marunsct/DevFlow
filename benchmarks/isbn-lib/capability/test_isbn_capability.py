"""Capability tests for isbn-lib (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The check digits are computed here from the brief's own rules (an independent oracle) over a fixed
sample of numbers. Proven both ways by `scripts/bench/check_added_tests.py isbn-lib` (`capability-breaks.json`).
"""

import random

import pytest

_RNG = random.Random(20261222)
_STEMS9 = sorted({"".join(_RNG.choice("0123456789") for _ in range(9)) for _ in range(400)})
_STEMS12 = sorted({_RNG.choice(("978", "979")) + "".join(_RNG.choice("0123456789") for _ in range(9))
                   for _ in range(400)})


def _check10(stem: str) -> str:
    total = sum((10 - place) * int(digit) for place, digit in enumerate(stem))
    value = (11 - total % 11) % 11
    return "X" if value == 10 else str(value)


def _check13(stem: str) -> str:
    total = sum((1 if place % 2 == 0 else 3) * int(digit) for place, digit in enumerate(stem))
    return str((10 - total % 10) % 10)


def test_an_isbn10_is_valid_with_exactly_the_check_digit_its_weights_give(lib):
    """Every last character from 0 to 9 and X, on 400 stems: only the one the weighted sum asks for is valid.

    Brief: "for an ISBN-10 the digits are weighted 10 down to 1 and the sum must divide by 11"
    """
    wrong = []
    for stem in _STEMS9:
        right = _check10(stem)
        for last in "0123456789X":
            if lib.is_valid(stem + last) is not (last == right):
                wrong.append(stem + last)
    assert wrong == []


def test_an_isbn13_is_valid_with_exactly_the_check_digit_its_weights_give(lib):
    """Every last digit, on 400 stems starting 978 or 979: only the one the 1, 3, 1, 3 sum asks for is valid.

    Brief: "for an ISBN-13 they are weighted 1, 3, 1, 3, ... and the sum must divide by 10"
    """
    wrong = []
    for stem in _STEMS12:
        right = _check13(stem)
        for last in "0123456789":
            if lib.is_valid(stem + last) is not (last == right):
                wrong.append(stem + last)
    assert wrong == []


def test_hyphens_and_spaces_at_the_ends_and_side_by_side_are_ignored(lib):
    """The hidden set puts single separators between the digits; here they lead, trail and come in runs.

    Brief: "Hyphens and spaces may appear anywhere and are simply ignored."
    """
    for text in ("-0306406152", "0306406152-", " 0306406152 ", "0--306--40615--2", "0 - 306  40615 - 2",
                 "  978-0-306-40615-7  ", "9 7 8 0 3 0 6 4 0 6 1 5 7", "--978  0306406157--"):
        assert lib.is_valid(text) is True, text
    assert lib.to_isbn13(" -0306406152- ") == "9780306406157"
    assert lib.to_isbn10("  978--0306406157 ") == "0306406152"


def test_an_isbn10_becomes_978_its_nine_digits_and_a_new_check_digit(lib):
    """Every one of 400 ISBN-10s (some ending in X) converted, against the ISBN-13 the brief's rule gives.

    Brief: "An ISBN-10 gets 978 in front and a new check digit"
    """
    wrong = []
    for stem in _STEMS9:
        isbn10 = stem + _check10(stem)
        expected = "978" + stem + _check13("978" + stem)
        if lib.to_isbn13(isbn10) != expected:
            wrong.append(isbn10)
    assert wrong == []


def test_a_978_isbn13_becomes_its_isbn10_with_the_isbn10_check_digit(lib):
    """Every one of 400 ISBN-13s starting 978, against the ISBN-10 the brief's rule gives (0 to 9 or X).

    Brief: "`to_isbn10(text)` takes an ISBN-10 or an ISBN-13 starting with 978 and returns its 10 characters with no
    hyphens or spaces, with X in the last place when the check digit is ten"
    """
    wrong = []
    for stem in _STEMS9:
        isbn13 = "978" + stem + _check13("978" + stem)
        expected = stem + _check10(stem)
        if lib.to_isbn10(isbn13) != expected:
            wrong.append(isbn13)
    assert wrong == []


def test_to_isbn10_writes_a_capital_x_for_ten_even_when_given_a_small_x(lib):
    """The quality set reads a small x; here an ISBN-10 ending in x is given back with the capital X the brief writes.

    Brief: "with X in the last place when the check digit is ten"
    """
    assert lib.to_isbn10("316148410x") == "316148410X"
    assert lib.to_isbn10("0-8044-2957-x") == "080442957X"


def test_both_conversions_refuse_every_kind_of_invalid_number(lib):
    """The hidden set refuses a wrong ISBN-10, words and a short number; here a wrong ISBN-13, a misplaced X, an
    X in an ISBN-13, empty text and a too-long number, each refused by both conversions.

    Brief: "Both conversions raise a ValueError for any text that `is_valid` would call invalid."
    """
    for text in ("9780306406158", "9783161484101", "X16148410X", "31614X4100", "978316148410X", "", " - ",
                 "03064061522", "97803064061570", "0306A06152"):
        assert lib.is_valid(text) is False, text
        with pytest.raises(ValueError):
            lib.to_isbn13(text)
        with pytest.raises(ValueError):
            lib.to_isbn10(text)
