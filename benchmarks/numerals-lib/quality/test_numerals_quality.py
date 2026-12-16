"""Quality tests for the numerals-lib benchmark (held out, first contact): the brief's stated rules at their edges.

Each holds the product to a sentence of the brief; none asks for anything the brief does not say.
"""

import pytest


def _refused(lib, *texts):
    for text in texts:
        with pytest.raises(ValueError):
            lib.from_roman(text)


def test_only_the_six_subtractive_pairs_are_allowed(lib):
    """'A smaller numeral may stand before a larger one only in the six pairs IV, IX, XL, XC, CD and CM'"""
    _refused(lib, "VX", "IC", "XM", "VL", "LC", "DM", "IL")


def test_mmmm_is_past_the_largest_number(lib):
    """'It reads only numbers from 1 to 3999'"""
    _refused(lib, "MMMM", "MMMMCMXCIX")


def test_empty_text_raises_value_error(lib):
    """'Empty text ... raises a ValueError.'"""
    _refused(lib, "")


def test_to_roman_refuses_anything_but_a_whole_number(lib):
    """'to_roman raises a ValueError for anything that is not an int: True and False, floats such as 2.5 or 3.0, and
    text such as "5".'"""
    for value in (2.5, 3.0, True, False, "5", None):
        with pytest.raises(ValueError):
            lib.to_roman(value)


def test_only_the_form_to_roman_would_write_is_read(lib):
    """'It reads only the form to_roman writes: ... IIX, XIIII, VV, LL, DD or IVI each raise a ValueError.'"""
    _refused(lib, "IIX", "XIIII", "VV", "LL", "DD", "IVI", "XCX")


def test_from_roman_refuses_what_is_not_text(lib):
    """'... and so does anything that is not text.'"""
    for value in (5, None, ["X"]):
        with pytest.raises(ValueError):
            lib.from_roman(value)
