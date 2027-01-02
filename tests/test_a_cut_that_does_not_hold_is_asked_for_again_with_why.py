"""A cut of a brief into parts that does not hold is asked for once more with why, then the brief runs whole (M2.7); a
part that stores records also lists them (M2.11)."""
from __future__ import annotations

import re

from app.graph import chained_parts
from chained_briefs import BRIEF, FREEZES, PAGE, RECORDS, reply

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LIST = "- `GET /records` answers 200 with the signed-in person's records."
CREATE = "- `POST /records` with a title and a note answers 201 with the record."
WITH_A_CREATE = RECORDS.replace(LIST, CREATE + "\n" + LIST)
BOTH = f"# Records\n\n{WITH_A_CREATE}\n\n{PAGE}\n"
HOLDS = reply([{"title": "Records", "text": WITH_A_CREATE, "freezes": FREEZES},
               {"title": "Records page", "text": PAGE, "freezes": ""}])
LISTED_LATER = reply([{"title": "Records", "text": WITH_A_CREATE.replace("\n" + LIST, ""), "freezes": FREEZES},
                      {"title": "Records page", "text": PAGE + "\n" + LIST, "freezes": ""}])
ONE_PART = reply([{"title": "All", "text": BRIEF, "freezes": ""}])


class Model:
    """A model that answers each reply in turn and keeps what it was sent."""

    def __init__(self, *replies: str) -> None:
        self.replies, self.sent = list(replies), []

    def __call__(self, prompt: str) -> str:
        self.sent.append(prompt)
        return self.replies.pop(0)


def test_a_second_cut_that_holds_is_taken_and_the_model_was_told_why_the_first_was_not():
    model = Model(ONE_PART, reply())

    done = chained_parts.cut(BRIEF, model)

    assert [part.title for part in done.parts] == ["Records", "Records page"]
    assert "the brief was not cut" in model.sent[1] and model.sent[1].startswith(model.sent[0])
    assert len(done.refused) == 1


def test_refused_twice_the_brief_runs_whole_and_both_reasons_are_kept():
    model = Model(ONE_PART, "no")

    done = chained_parts.cut(BRIEF, model)

    assert not done.parts and len(model.sent) == 2
    assert len(done.refused) == 2 and done.refused[0] != done.refused[1]


def test_a_cut_that_lists_records_in_a_later_part_than_it_creates_them_is_asked_for_again():
    model = Model(LISTED_LATER, HOLDS)

    done = chained_parts.cut(BOTH, model)

    assert "GET /records" in model.sent[1].split("was not taken")[1]
    assert LIST in done.parts[0].text


def test_a_cut_with_that_one_fault_is_still_taken_when_the_second_is_no_better():
    done = chained_parts.cut(BOTH, Model(LISTED_LATER, "no"))

    assert [part.title for part in done.parts] == ["Records", "Records page"]


def test_a_create_with_no_list_anywhere_or_one_in_its_own_or_an_earlier_part_is_no_fault():
    from app.graph import part_lists

    assert part_lists.created_but_listed_later(["`POST /signup` answers 201.", "`GET /notes`"]) == []
    assert part_lists.created_but_listed_later(["`GET/POST /notes`", "`GET /notes?tag=x`"]) == []
    assert part_lists.created_but_listed_later(["`GET /notes`", "`POST /notes`"]) == []
    assert part_lists.created_but_listed_later(["`POST /notes`, `GET /notes/{id}`", "`GET /notes?tag=x`"]) == [
        (1, "/notes", 2)]


def test_the_model_is_told_to_keep_a_list_with_its_create_and_why_a_cut_was_refused_in_clear_words():
    asked = chained_parts.request_for("# A brief", "part 1 is too large")

    assert "creates records also has the route that lists them" in asked
    assert "not taken: part 1 is too large" in asked
    assert not BANNED.search(asked)


def test_a_later_part_is_told_to_bring_up_to_date_the_earlier_test_its_change_makes_stale():
    """M2.16: told its tests "stay as they are", a part left one asserting the whole list its own change added to."""
    parts = chained_parts.parts_in(reply())

    told = chained_parts.brief_of(parts, 1)

    assert "brought up to date in the same change" in told and "stay as they are" not in told
    assert not BANNED.search(told)
