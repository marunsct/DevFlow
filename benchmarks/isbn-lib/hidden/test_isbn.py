"""Hidden acceptance tests for the isbn-lib benchmark (held out, first contact), written from brief.md alone."""

import pytest


def test_a_right_isbn10_is_valid(lib):
    assert lib.is_valid("0306406152") is True


def test_a_right_isbn13_is_valid(lib):
    assert lib.is_valid("9780306406157") is True


def test_a_wrong_check_digit_is_invalid(lib):
    assert lib.is_valid("0306406153") is False
    assert lib.is_valid("9780306406158") is False


def test_hyphens_and_spaces_are_ignored(lib):
    assert lib.is_valid("0-306-40615-2") is True
    assert lib.is_valid("978 0 306 40615 7") is True
    assert lib.is_valid("978-0-306 40615-7") is True


def test_an_isbn10_may_end_in_x_for_ten(lib):
    assert lib.is_valid("316148410X") is True
    assert lib.is_valid("3-16-148410-X") is True


def test_an_isbn10_becomes_its_isbn13(lib):
    assert lib.to_isbn13("0-306-40615-2") == "9780306406157"
    assert lib.to_isbn13("316148410X") == "9783161484100"


def test_a_978_isbn13_becomes_its_isbn10(lib):
    assert lib.to_isbn10("978-0-306-40615-7") == "0306406152"


def test_a_979_isbn13_has_no_isbn10(lib):
    assert lib.is_valid("9791000000008") is True
    with pytest.raises(ValueError):
        lib.to_isbn10("9791000000008")


def test_converting_an_invalid_isbn_raises_value_error(lib):
    for text in ("0306406153", "not an isbn", "12345"):
        with pytest.raises(ValueError):
            lib.to_isbn13(text)
        with pytest.raises(ValueError):
            lib.to_isbn10(text)
