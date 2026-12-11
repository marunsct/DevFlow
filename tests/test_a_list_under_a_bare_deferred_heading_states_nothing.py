"""A list headed by a bare line such as "DEFERRED, NOT IN THIS RELEASE" leaves things out, as one headed "## Deferred".

Measured on a delivered run: the specification's scope section listed "any output file" under a bare uppercase heading
(no '#', no colon); the contradiction check read the item as a statement that the product has an output file, paired
it with "no output file" in the interface section, and a design review's open point followed. Seven such points
reached the delivery notes of a command-line tool whose specification said one thing.
"""
from __future__ import annotations

from app.graph import design_revision_cross_checked as cross

SCOPE = """This release builds a single-file summary tool.

COVERED BY THIS RELEASE
- One positional argument: the file to summarise. No other flag is added.

DEFERRED, NOT IN THIS RELEASE
- Summarising several files at once, globbing, stdin input.
- Any delimiter or encoding flag, any output file, any filter, sort or column-selection option.

The tool reads one file."""

INTERFACE = "NO OTHER INTERFACE: no subcommands, no config file, no stdin reading, no output file."


def test_an_item_under_a_bare_deferred_heading_is_no_statement_of_the_product():
    said = cross.claims(SCOPE)

    assert not any("any output file" in line for line in said)


def test_the_items_of_a_bare_covered_heading_are_still_statements():
    said = cross.claims(SCOPE)

    assert any("One positional argument" in line for line in said)


def test_the_deferred_item_and_the_interface_denial_are_no_contradiction():
    pairs = cross.opposite_statements({"product_scope": cross.claims(SCOPE)}, {"interface": cross.claims(INTERFACE)})

    assert pairs == []


def test_a_list_after_a_sentence_ending_the_deferred_heading_is_ordinary_again():
    text = "DEFERRED, NOT IN THIS RELEASE\n- an output file\nThe tool writes an output file.\n- one more output file"

    assert any("one more output file" in line for line in cross.claims(text))


def test_a_long_sentence_naming_deferral_above_a_list_is_not_a_heading():
    text = "Everything the brief asks for is covered and nothing is deferred in this release at all\n- an output file"

    assert any("an output file" in line for line in cross.claims(text))
