"""A dispute ruling whose quoted standard is mostly the standard's own words, with a line of the judge's own, holds.

Measured on one run: three rulings in a row rightly called a test wrong - it expects `done=True` for an item it never
marked done - quoting "AC-3: Create an item with a title; it starts not done. POST /items with {"title": ...} answers
201 with the item." and adding "The spec's ItemCreate request body has only a title field - no done parameter." Each
sentence had to be found in the standard, so the judge's own summary line refused every ruling and the sprint was
planned again three times. A quote made up mostly of what the standard does not say is still refused.

Also measured: `"when it is empty, all are shown" - meaning every bookmark in the database` was refused (one sentence
of 12 words, needing 8 of them in a row in the standard, though its quoted half was verbatim); and (LF.771) the
standard's sentence, then the judge's working after a full stop, was refused for both of two tests that miscounted
characters, and the run went on fixing a product that counted right.
"""
import pytest

from app.agents import suite_dispute as sd

ITEMS = ("- AC-3 Create an item with a title; it starts not done\n"
         "POST /items with {\"title\": ...} answers 201 with the item, or 400 when the title is empty.\n")
FILTER = ('- A text field labelled "Filter by tag" shows only the bookmarks with exactly that tag; when it is empty, '
          'all are shown\n')
COUNTS = ("- AC-7 A word is a run of letters, digits and apostrophes. characters counts every character, newlines "
          "included. lines is the number of lines; a last line without a newline still counts\n")
WORKING = (" The string 'hello world\\nfoo bar baz' is 23 characters long (11 + 1 newline + 11), so the test asserts a "
           "value its own steps never produce.")


@pytest.mark.parametrize(("quoted", "standard", "holds"), [
    pytest.param("AC-3: Create an item with a title; it starts not done. POST /items with {\"title\": ...} answers 201 "
                 "with the item. The spec's ItemCreate request body has only a title field - no done parameter.",
                 ITEMS, True, id="two lines of the standard and one summary"),
    pytest.param("Every test must be independent and never rely on restarts or ordering of any kind. Items keep their "
                 "done status only when marked through the update route on every single call. AC-3.",
                 ITEMS, False, id="a quote mostly not in the standard"),
    pytest.param("Name a test only when it could not pass for any product that does it.",
                 ITEMS, False, id="a sentence of the instructions alone"),
    pytest.param('"when it is empty, all are shown" — meaning every bookmark',
                 FILTER, True, id="a short quote with a gloss after a dash"),
    pytest.param('"all are shown" — meaning every record ever stored by any user of any service anywhere in the world',
                 FILTER, False, id="a gloss longer than its quote"),
    pytest.param("characters counts every character, newlines included." + WORKING,
                 COUNTS, True, id="the standard's sentence then the judge's working"),
    pytest.param("characters exclude the final newline of a file." + WORKING,
                 COUNTS, False, id="an opening sentence the standard does not hold"),
])
def test_a_quoted_standard_holds_only_when_it_is_mostly_the_standard_s_own_words(quoted, standard, holds):
    assert bool(sd._the_standard_holds(quoted, standard)) is holds
