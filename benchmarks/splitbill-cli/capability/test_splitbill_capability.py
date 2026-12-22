"""Capability tests for splitbill-cli (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. `conftest.py` (the hidden set's, unchanged) finds and runs the program.
Proven both ways by `scripts/bench/check_added_tests.py splitbill-cli` (`capability-breaks.json`).
"""

import random
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from conftest import balances, refused, run, write


def _exact(people, payments):
    """Each person's balance worked out exactly: what they paid minus their share of every payment."""
    owed = {name: Fraction(0) for name in people}
    for payer, cents, sharers in payments:
        amount = Fraction(cents, 100)
        owed[payer] += amount
        for name in sharers:
            owed[name] -= amount / len(sharers)
    return owed


def _near_a_rounding(found, exact):
    """Whether `found` is the exact balance rounded to cents (either neighbour when it sits on a half cent)."""
    cents = exact * 100
    candidates = {Decimal(cents.numerator) / Decimal(cents.denominator)}
    candidates = {c.quantize(Decimal(1), rounding=ROUND_HALF_UP) for c in candidates}
    if (cents - int(cents)) in (Fraction(1, 2), Fraction(-1, 2)):
        candidates |= {Decimal(int(cents)), Decimal(int(cents)) + (1 if cents > 0 else -1)}
    return any(abs(Decimal(str(found)) * 100 - c) < Decimal("0.1") for c in candidates)


def test_balances_over_many_payments_are_exact_shares_rounded_once(tmp_path):
    """Sixty payments in cents, some shared by all and some by a list: every balance is the exact one rounded to
    cents (rounding each share first drifts by cents).

    Brief: "It prints each person's balance: what they paid minus their share of everything"
    """
    rng = random.Random(2338)
    people = ["anna", "ben", "cara", "dev", "eli", "fay", "gus"]
    lines, payments = ["people: " + " ".join(people)], []
    for n in range(60):
        payer, cents = rng.choice(people), rng.randint(1, 20000)
        if rng.random() < 0.5:
            sharers = people
            lines.append(f"{payer} {cents // 100}.{cents % 100:02d} shopping run {n}")
        else:
            sharers = rng.sample(people, rng.randint(1, 5))
            lines.append(f"{payer} {cents // 100}.{cents % 100:02d} shopping run {n} | {', '.join(sharers)}")
        payments.append((payer, cents, sharers))
    found = balances(tmp_path, lines)
    exact = _exact(people, payments)
    assert set(found) == set(people), found
    wrong = {name: (found[name], float(exact[name])) for name in people if not _near_a_rounding(found[name], exact[name])}
    assert wrong == {}, wrong


def test_a_list_is_read_whether_or_not_a_space_follows_each_comma(tmp_path):
    """Brief: "unless the line ends with `|` and a list of names separated by commas; then it is shared equally by just
    those people"
    """
    for listed in ("ben,cara", "ben, cara", "ben ,cara"):
        found = balances(tmp_path, ["people: anna ben cara dev", f"anna 30 museum tickets | {listed}"])
        assert {n: round(v, 2) for n, v in found.items()} == {"anna": 30, "ben": -15, "cara": -15, "dev": 0}, \
            (listed, found)


def test_names_on_the_people_line_may_be_separated_by_more_than_one_space(tmp_path):
    """Splitting on each single space makes an empty name, which then shares every payment or is listed.

    Brief: "The first line is `people:` followed by everyone's name, separated by spaces."
    """
    found = balances(tmp_path, ["people:  anna   ben  cara", "anna 90 cabin deposit"])
    assert {n: round(v, 2) for n, v in found.items()} == {"anna": 60, "ben": -30, "cara": -30}, found


def test_an_amount_with_other_characters_in_it_is_refused_naming_the_line(tmp_path):
    """A reader that takes the number at the start of the word (parseFloat) reads "12abc" as 12 and "1,50" as 1.

    Brief: "or an amount is not a number above 0, tell me the line number (counting every line of the file from 1)
    and stop with an error code."
    """
    for n, amount in enumerate(("12abc", "1,50", "12.5.3", "7€")):
        done = run(write(tmp_path, ["people: anna ben", "", "anna 10 coffee", f"ben {amount} lunch"], f"t{n}.txt"),
                   cwd=tmp_path)
        assert refused(done, 4), (amount, done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_a_payment_with_no_amount_is_refused_naming_the_line(tmp_path):
    """Brief: "or an amount is not a number above 0, tell me the line number (counting every line of the file from 1)
    and stop with an error code."
    """
    for n, line in enumerate(("cara", "cara | anna, ben")):
        done = run(write(tmp_path, ["people: anna ben cara", "# day one", "anna 10 coffee", line], f"t{n}.txt"),
                   cwd=tmp_path)
        assert refused(done, 4), (line, done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_a_first_line_that_is_a_comment_or_empty_is_not_a_people_line(tmp_path):
    """Comments and empty lines are skipped only among the payments; the brief says the first line is the people line.

    Brief: "The same, without a line number, if the first line isn't a people line or the file isn't there."
    """
    for n, first in enumerate(("# our summer trip", "")):
        done = run(write(tmp_path, [first, "people: anna ben", "anna 10 coffee"], f"t{n}.txt"), cwd=tmp_path)
        assert refused(done), (repr(first), done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_the_readable_report_lists_someone_with_a_balance_of_0(tmp_path):
    """The hidden set checks zeros in the JSON only.

    Brief: "Everyone on the people line is listed, even with a balance of 0."
    """
    done = run(write(tmp_path, ["people: anna ben cara dev", "anna 30 ferry | anna, ben"]), cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    for name in ("anna", "ben", "cara", "dev"):
        assert name in done.stdout.lower(), (name, done.stdout)
