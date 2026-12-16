"""A contract line giving a usage synopsis is kept by a product printing one with the same options.

Measured on one release that passed every hidden and quality test: the specification's line was
`python -m wordstats --help -> stdout 'usage: python -m wordstats [-h] [--json] [--top N] FILE'`; the argument parser
printed `... [--top N] file` and its description, and the release was held not deliverable for the case of one word.
"""
from __future__ import annotations

from app.acceptance.interface_contract import what_the_printed_text_shows

LINE = "usage: python -m wordstats [-h] [--json] [--top N] FILE"


def test_a_synopsis_with_a_value_word_in_another_case_keeps_the_line():
    printed = ("usage: python -m wordstats [-h] [--json] [--top N] file\n\nReport word, line and character counts "
               "for a text file.\n\npositional arguments:\n  file\n")
    assert what_the_printed_text_shows(printed, "", LINE)[0] == "kept"


def test_a_synopsis_wrapped_over_lines_with_another_value_word_keeps_the_line():
    printed = "usage: python -m wordstats [-h] [--json]\n                       [--top COUNT] FILE\n"
    assert what_the_printed_text_shows(printed, "", LINE)[0] == "kept"


def test_a_synopsis_missing_an_option_the_line_names_still_breaks_it():
    assert what_the_printed_text_shows("usage: python -m wordstats [-h] [--top N] file\n", "", LINE)[0] == "broken"


def test_text_that_is_no_synopsis_still_breaks_it():
    assert what_the_printed_text_shows("Report word counts. --json --top -h\n", "", LINE)[0] == "broken"
