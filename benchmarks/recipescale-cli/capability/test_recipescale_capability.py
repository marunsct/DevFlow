"""Capability tests for recipescale-cli (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The expected quantities are computed here with exact fractions (an independent oracle); half-way cases
are left out, as the brief does not say which way they go. Proven both ways by
`scripts/bench/check_added_tests.py recipescale-cli` (`capability-breaks.json`).
"""

from fractions import Fraction

from conftest import run, scaled, scaled_json, write

_QUANTITIES = ("1", "2", "3", "5", "7", "10", "25", "200", "333", "0.5", "1.5", "2.25", "0.1", "0.3", "1.75", "12.5",
               "0.01", "1/2", "1/3", "2/3", "3/4", "1/8", "5/6", "3/2")
_PAIRS = ((1, 3), (2, 3), (3, 2), (3, 5), (4, 6), (6, 4), (7, 10), (8, 3), (12, 1), (12, 7), (3, 100), (9, 4))


def _exact(text: str) -> Fraction:
    return Fraction(text)


def _printed(value: Fraction) -> str | None:
    """The quantity as the brief prints it: rounded to two places, no trailing zeros; None on a half-way case."""
    hundredths = value * 100
    if hundredths.denominator == 2:
        return None
    cents = int(hundredths + Fraction(1, 2))
    whole, part = divmod(cents, 100)
    return f"{whole}.{part:02d}".rstrip("0").rstrip(".") or "0"


def test_every_new_quantity_is_the_exact_ratio_rounded_to_two_places(tmp_path):
    """Whole, decimal and fraction quantities over twelve changes of size, each against the exact value rounded.

    Brief: "A new quantity is always printed as a plain number, rounded to two decimal places, without trailing zeros"
    """
    wrong = []
    for old, new in _PAIRS:
        lines, expected = [f"serves {old}"], []
        for quantity in _QUANTITIES:
            shown = _printed(_exact(quantity) * new / old)
            if shown is None:
                continue
            lines.append(f"{quantity} units of item")
            expected.append(f"{shown} units of item")
        printed = scaled(tmp_path, lines, new)
        if printed[1:] != expected:
            wrong.append((old, new, [(want, got) for want, got in zip(expected, printed[1:]) if want != got]
                          or printed))
    assert wrong == []


def test_large_quantities_are_printed_in_full(tmp_path):
    """A number format that shortens large numbers (an exponent, or six significant digits) is not a plain number.

    Brief: "A new quantity is always printed as a plain number"
    """
    printed = scaled(tmp_path, ["serves 2", "1500000 g rice", "123456.78 g sugar", "12345.5 ml water"], 3)
    assert printed[1:] == ["2250000 g rice", "185185.17 g sugar", "18518.25 ml water"], printed


def test_a_line_with_a_number_later_but_not_at_its_start_is_unchanged(tmp_path):
    """The hidden set's unchanged lines hold no number at all; here a number sits later in the line.

    Brief: "Lines that don't start with a quantity are printed unchanged."
    """
    lines = ["juice of 2 lemons", "salt, 1/2 tsp", "eggs: 3", "large 2.5 kg pumpkin", "oven at 180 degrees"]
    printed = scaled(tmp_path, ["serves 2", *lines, "100 g butter"], 4)
    assert printed[1:] == [*lines, "200 g butter"], printed


def test_json_serves_is_a_whole_number_and_lines_are_the_printed_lines(tmp_path):
    """The hidden set compares serves with ==, which 8.0 or "8" could pass, and has no decimal or fraction line.

    Brief: "it prints the result as JSON instead: `{"serves": 6, "lines": ["300 g flour", ...]}`, where `lines` holds
    the scaled ingredient lines, without the `serves` line"
    """
    recipe = ["serves 4", "200 g flour", "1/2 cup milk", "1.5 tsp salt", "3 eggs", "a pinch of nutmeg"]
    found = scaled_json(tmp_path, recipe, 6)
    assert type(found["serves"]) is int and found["serves"] == 6, found
    assert found["lines"] == ["300 g flour", "0.75 cup milk", "2.25 tsp salt", "4.5 eggs", "a pinch of nutmeg"], found
    assert scaled(tmp_path, recipe, 6)[1:] == found["lines"]


def test_a_serves_line_that_is_not_a_whole_number_of_one_or_more_is_refused(tmp_path):
    """The hidden set refuses no serves line, serves 0 and a word; here a decimal, a negative, no number, an empty file.

    Brief: "if its first line isn't `serves` with a whole number of 1 or more"
    """
    for first in (["serves 2.5"], ["serves -4"], ["serves"], ["serves 1/2"]):
        done = run(write(tmp_path, [*first, "3 eggs"]), "--serves", "4", cwd=tmp_path)
        assert done.returncode != 0 and done.stderr.strip() and "Traceback" not in done.stderr + done.stdout, \
            (first, done.returncode, done.stderr[-300:], done.stdout[-200:])
    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    done = run(str(empty), "--serves", "4", cwd=tmp_path)
    assert done.returncode != 0 and done.stderr.strip() and "Traceback" not in done.stderr + done.stdout, \
        (done.returncode, done.stderr[-300:], done.stdout[-200:])
