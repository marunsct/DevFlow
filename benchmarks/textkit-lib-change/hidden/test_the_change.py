"""Hidden tests for the change: a slug separator, initials and a reading time (brief.md's Interface)."""

import pytest

import textkit


def test_slugify_uses_the_separator_it_is_given():
    assert textkit.slugify("Hello, World!", separator="_") == "hello_world"
    assert textkit.slugify("  --Rock & Roll 2024--  ", separator=".") == "rock.roll.2024"
    assert textkit.slugify("Hello, World!", separator="") == "helloworld"


def test_initials_of_every_word():
    assert textkit.initials("ada  lovelace\tbyron") == "ALB"
    assert textkit.initials("grace\nbrewster murray hopper") == "GBMH"
    assert textkit.initials("") == ""
    assert textkit.initials("   ") == ""


def test_reading_time_rounds_up_to_whole_minutes():
    assert textkit.reading_time("word " * 201) == 2
    assert textkit.reading_time("word " * 200) == 1
    assert textkit.reading_time("one") == 1
    assert textkit.reading_time("a b c d e f g", words_per_minute=3) == 3


def test_a_text_with_no_words_takes_no_time():
    assert textkit.reading_time("") == 0
    assert textkit.reading_time(" \n\t ") == 0


def test_a_reading_speed_below_one_raises():
    for speed in (0, -5):
        with pytest.raises(ValueError):
            textkit.reading_time("some words here", words_per_minute=speed)
