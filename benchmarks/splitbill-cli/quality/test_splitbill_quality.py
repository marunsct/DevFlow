"""Quality tests for the splitbill-cli benchmark (held out, first contact): the brief's stated rules at their edges."""

from conftest import balances, refused, run, same, write


def test_a_share_that_does_not_divide_evenly_is_rounded_to_cents(tmp_path):
    """'each balance rounded to cents.'"""
    found = balances(tmp_path, ["people: anna ben cara", "anna 100 dinner"])
    assert same(found, {"anna": 66.67, "ben": -33.33, "cara": -33.33}), found


def test_numbers_in_the_words_about_a_payment_are_not_amounts(tmp_path):
    """'Each other line is one payment: who paid, the amount, and a few words about it.'"""
    found = balances(tmp_path, ["people: anna ben cara", "anna 45 2 nights at the 3 star inn"])
    assert same(found, {"anna": 30, "ben": -15, "cara": -15}), found


def test_an_amount_of_zero_or_below_is_refused_naming_the_line(tmp_path):
    """'or an amount is not a number above 0, tell me the line number ... and stop with an error code.'"""
    zero = run(write(tmp_path, ["people: anna ben", "anna 0 nothing at all"], "zero.txt"), cwd=tmp_path)
    assert refused(zero, 2), (zero.returncode, zero.stderr[-300:], zero.stdout[-200:])
    below = run(write(tmp_path, ["people: anna ben", "", "ben -10 a refund"], "below.txt"), cwd=tmp_path)
    assert refused(below, 3), (below.returncode, below.stderr[-300:], below.stdout[-200:])


def test_someone_after_the_bar_who_is_not_on_the_people_line_is_refused_naming_the_line(tmp_path):
    """'If a payer or anyone after the `|` is not on the people line ... tell me the line number'"""
    done = run(write(tmp_path, ["people: anna ben", "anna 20 cake | ben, zoe"]), cwd=tmp_path)
    assert refused(done, 2), (done.returncode, done.stderr[-300:], done.stdout[-200:])
