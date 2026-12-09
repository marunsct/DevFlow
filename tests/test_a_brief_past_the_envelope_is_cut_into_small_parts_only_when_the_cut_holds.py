"""A red brief is cut into two or three small parts only when the cut holds (LF.2118, review 2026-12-09 item 7).

Measured: the small route passes nearly every scored run and a brief past the measured envelope none, after one to two
days each. The cut that turns one into the other is a model's answer, so it is taken only when every part is green by
the fit check, the parts carry every statement of the brief, none is empty, each but the last names the interface it
hands on, and there are two or three; on any doubt the brief runs whole as before.
"""
from __future__ import annotations

import re

import pytest

from app.graph import chained_parts, run_fit
from chained_briefs import BRIEF, FREEZES, PAGE, RECORDS, answering, reply

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture(autouse=True)
def a_measured_model(monkeypatch):
    """The configured model with a measured tier, as the fit check reads it at a run's start."""
    monkeypatch.setattr("app.stacks.support_matrix.the_model_and_its_tier", lambda: ("a-model", "standard"))


def test_the_brief_is_red_and_each_of_its_parts_is_green():
    """The premise of the fixtures: the brief is past the envelope, and what each part adds is inside it."""
    assert run_fit.at_the_start(BRIEF)["verdict"] == "red"
    assert run_fit.at_the_start(f"# Records\n\n{RECORDS}")["verdict"] == "green"
    assert run_fit.at_the_start(f"# Page\n\n{PAGE}")["verdict"] == "green"


def test_a_cut_that_holds_gives_the_parts_in_build_order_with_the_interface_each_hands_on():
    cut = chained_parts.cut(BRIEF, answering(reply()))

    assert cut.why_not == ""
    assert [(part.title, part.freezes) for part in cut.parts] == [("Records", FREEZES), ("Records page", "")]


@pytest.mark.parametrize("parts, why", [
    ([{"title": "All", "text": BRIEF, "freezes": ""}], "1 part(s)"),
    ([{"title": f"P{n}", "text": RECORDS if n % 2 else PAGE, "freezes": "x"} for n in range(4)], "4 parts"),
    ([{"title": "Records", "text": RECORDS, "freezes": FREEZES},
      {"title": "Records page", "text": PAGE.replace("- Each listed record can be removed\n", ""), "freezes": ""}],
     "in no part"),
    ([{"title": "Records", "text": RECORDS, "freezes": FREEZES},
      {"title": "Everything", "text": BRIEF, "freezes": ""}], "part 2 is red"),
    ([{"title": "Records", "text": RECORDS, "freezes": FREEZES}, {"title": "Records page", "text": " ", "freezes": ""}],
     "part 2 is empty"),
    ([{"title": "Records", "text": RECORDS, "freezes": ""}, {"title": "Records page", "text": PAGE, "freezes": ""}],
     "names no interface"),
], ids=["one part", "four parts", "a statement left out", "a part past the envelope", "an empty part",
        "no interface handed on"])
def test_a_cut_in_doubt_is_no_cut_and_says_why(parts, why):
    cut = chained_parts.cut(BRIEF, answering(reply(parts)))

    assert cut.parts == ()
    assert why in cut.why_not


def test_a_reply_with_no_parts_and_a_failed_call_are_no_cut():
    def failing(prompt: str) -> str:
        raise TimeoutError("no answer in time")

    unreadable = chained_parts.cut(BRIEF, answering("I would cut it in two."))
    failed = chained_parts.cut(BRIEF, failing)

    assert (unreadable.parts, failed.parts) == ((), ())
    assert "no parts" in unreadable.why_not and "no answer in time" in failed.why_not


def test_the_model_is_sent_the_brief_and_told_to_copy_every_statement_and_name_what_each_part_hands_on():
    asked: list[str] = []

    chained_parts.cut(BRIEF, lambda prompt: asked.append(prompt) or reply())

    assert len(asked) == 1 and BRIEF.strip() in asked[0]
    assert "word for word" in asked[0] and "two or three" in asked[0] and '"freezes"' in asked[0]


def test_the_cut_s_request_avoids_the_banned_words():
    assert not BANNED.search(chained_parts.CUT_PROMPT)
