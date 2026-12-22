"""Hidden tests for the change: small letters, is_roman and add_roman (brief.md's Interface)."""

import pytest


def _fn(lib, name):
    found = getattr(lib, name, None)
    assert callable(found), f"the package has no function {name}"
    return found


def test_to_roman_writes_small_letters_when_asked(lib):
    assert lib.to_roman(14, lower=True) == "xiv"
    assert lib.to_roman(1994, lower=True) == "mcmxciv"
    assert lib.to_roman(1994, lower=False) == "MCMXCIV"
    assert [n for n in range(1, 4000) if lib.to_roman(n, lower=True) != lib.to_roman(n).lower()] == []


def test_to_roman_in_small_letters_still_refuses_what_it_refused(lib):
    assert lib.to_roman(9, lower=True) == "ix"
    for bad in (0, -3, 4000, 2.0, True, "5"):
        with pytest.raises(ValueError):
            lib.to_roman(bad, lower=True)


def test_is_roman_answers_a_bool_and_never_raises(lib):
    is_roman = _fn(lib, "is_roman")
    for text in ("XIV", "xiv", "MmXxIv", "MMMCMXCIX", "I"):
        assert is_roman(text) is True, text
    for value in ("IIII", "", "VX", "IIX", "IVI", "MMMM", "X1", " X", None, 5, 3.0, b"XIV", ["X"]):
        assert is_roman(value) is False, value


def test_add_roman_adds_two_numerals_in_any_case(lib):
    add_roman = _fn(lib, "add_roman")
    assert add_roman("XIV", "vi") == "XX"
    assert add_roman("mcmxc", "Iv") == "MCMXCIV"
    assert add_roman("MMM", "CMXCIX") == "MMMCMXCIX"


def test_add_roman_refuses_a_bad_numeral_or_a_sum_past_3999(lib):
    add_roman = _fn(lib, "add_roman")
    for a, b in (("MMM", "M"), ("MMMCMXCIX", "I"), ("IIII", "I"), ("X", "VX"), ("", "I"), (5, "I")):
        with pytest.raises(ValueError):
            add_roman(a, b)
