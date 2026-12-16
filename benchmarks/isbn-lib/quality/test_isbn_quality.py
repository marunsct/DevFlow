"""Quality tests for the isbn-lib benchmark (held out, first contact): the brief's stated rules at their edges.

Each holds the product to a sentence of the brief; none asks for anything the brief does not say.
"""


def test_a_lower_case_x_counts_as_ten(lib):
    """'An ISBN-10 may end in X or x, which stands for ten.'"""
    assert lib.is_valid("316148410x") is True
    assert lib.to_isbn13("3-16-148410-x") == "9783161484100"


def test_x_anywhere_but_the_last_place_of_an_isbn10_is_invalid(lib):
    """'An X anywhere else, in an ISBN-13 too, makes the text invalid.'"""
    assert lib.is_valid("X16148410X") is False
    assert lib.is_valid("31614X4100") is False
    assert lib.is_valid("978316148410X") is False


def test_a_wrong_length_or_another_letter_is_invalid(lib):
    """'... so does any other letter or a number of digits other than 10 or 13.'"""
    for text in ("030640615", "03064061522", "978030640615", "97803064061577", "", "   ", "0306A06152",
                 "ISBN0306406152"):
        assert lib.is_valid(text) is False, text


def test_an_isbn10_whose_check_digit_is_ten_ends_in_x(lib):
    """'to_isbn10 ... returns its 10 characters, with X in the last place when the check digit is ten.'"""
    assert lib.to_isbn10("978-0-8044-2957-3") == "080442957X"
    assert lib.to_isbn10("9783161484100") == "316148410X"


def test_an_isbn13_given_to_to_isbn13_comes_back_as_its_digits(lib):
    """'A valid ISBN-13 comes back as its 13 digits.'"""
    assert lib.to_isbn13("978-0-306-40615-7") == "9780306406157"
    assert lib.to_isbn13("979 10 00000 00 8") == "9791000000008"


def test_an_isbn10_given_to_to_isbn10_comes_back_without_separators(lib):
    """'to_isbn10(text) takes an ISBN-10 or an ISBN-13 starting with 978 and returns its 10 characters'"""
    assert lib.to_isbn10("0-306-40615-2") == "0306406152"
