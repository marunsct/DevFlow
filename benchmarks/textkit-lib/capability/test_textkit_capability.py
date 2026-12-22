"""Capability tests for textkit-lib (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. Proven both ways by `scripts/bench/check_added_tests.py textkit-lib` (`capability-breaks.json`).
"""

import re
import string

import pytest

import textkit


def test_every_character_that_is_not_a_letter_or_digit_separates_words_in_a_slug():
    """Slug makers often drop apostrophes or keep dots; the brief turns each of them into a hyphen like any other.

    Brief: "`textkit.slugify(text)` returns the text's letters and digits in lower case, with each run of any other
    characters turned into a single hyphen and no hyphen at either end"
    """
    others = [c for c in string.printable if not c.isalnum()]
    assert [c for c in others if textkit.slugify(f"Ab{c}Cd") != "ab-cd"] == []
    assert textkit.slugify("Don't Stop") == "don-t-stop"
    assert textkit.slugify("v1.2.3 (beta)") == "v1-2-3-beta"
    assert textkit.slugify("Rock 'n' Roll") == "rock-n-roll"


def test_a_slug_matches_the_rule_on_every_ascii_text_tried():
    """Checked against the rule written out here, on texts mixing letters, digits and runs of other characters.

    Brief: "`textkit.slugify(text)` returns the text's letters and digits in lower case, with each run of any other
    characters turned into a single hyphen and no hyphen at either end"
    """
    pieces = ["", "A", "z", "Q9", "07", " ", "--", "'", ". ", "_", "&&", "\t\n", "!?", "Mixed", "x"]
    texts = [a + b + c for a in pieces for b in pieces for c in pieces]

    def rule(text):
        return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")

    assert [t for t in texts if textkit.slugify(t) != rule(t)] == []


def test_word_count_splits_on_every_kind_of_whitespace():
    """Vertical tabs, form feeds and the no-break and em spaces are whitespace as much as a space is.

    Brief: "`textkit.word_count(text)` returns the number of words, a word being a run of characters that are not
    whitespace"
    """
    assert textkit.word_count("a\x0bb\x0cc\u00a0d\u2003e\u3000f") == 6
    assert textkit.word_count("\u00a0\u2003 \x0b") == 0


def test_word_count_keeps_punctuation_inside_a_word():
    """A word is everything between whitespace, so punctuation never splits one and never is one's end.

    Brief: "`textkit.word_count(text)` returns the number of words, a word being a run of characters that are not
    whitespace"
    """
    assert textkit.word_count("don't stop-now, ok.") == 3
    assert textkit.word_count("e-mail me@example.com -- 3.14 !") == 5
    assert textkit.word_count("...") == 1


def test_truncate_keeps_the_characters_it_cuts_at_exactly():
    """A shortener that trims the space before the suffix, or backs off to a whole word, is shorter than the limit
    or keeps fewer characters than the brief says.

    Brief: "otherwise the first `limit - len(suffix)` characters followed by `suffix`, exactly `limit` characters in all"
    """
    assert textkit.truncate("Hello world again", 9) == "Hello ..."
    assert textkit.truncate("one two three four", 12, suffix=" [more]") == "one t [more]"
    text = "The quick brown fox jumps over the lazy dog"
    for suffix in ("...", "~", "", " >>"):
        for limit in range(len(suffix), len(text)):
            assert textkit.truncate(text, limit, suffix=suffix) == text[:limit - len(suffix)] + suffix, (limit, suffix)


def test_a_limit_equal_to_the_suffix_s_length_is_allowed():
    """Only a limit smaller than the suffix's length is refused; one equal to it gives the suffix alone.

    Brief: "A `limit` smaller than the suffix's length raises `ValueError`."
    """
    assert textkit.truncate("abcdef", 3) == "..."
    assert textkit.truncate("abcdef", 1, suffix="~") == "~"
    assert textkit.truncate("abcdef", 0, suffix="") == ""
    with pytest.raises(ValueError):
        textkit.truncate("abcdef", 0, suffix="~")


def test_title_case_takes_a_word_as_everything_between_whitespace():
    """Python's own `str.title` upper-cases a letter after an apostrophe ("It'S"); the brief's word runs from one
    whitespace to the next, so only its first letter is upper-cased.

    Brief: "`textkit.title_case(text)` upper-cases the first letter of every word and lower-cases the rest"
    """
    assert textkit.title_case("it's DON'T they're") == "It's Don't They're"
    assert textkit.title_case("o'BRIEN's  café\tÉCOLE") == "O'brien's  Café\tÉcole"
