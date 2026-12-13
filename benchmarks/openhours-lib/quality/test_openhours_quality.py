"""Quality tests for the openhours-lib benchmark (held out): the brief held to its edges, scored apart from the hidden
tests. The library is asked as for the hidden tests (`conftest.py`)."""

import threading

from conftest import at, shop

WEEK = "Mon-Fri 09:00-17:30; Sat 10:00-14:00"
LUNCH = "Mon-Tue 09:00-17:30; Wed 09:00-12:00, 13:00-18:00; Thu-Fri 09:00-17:30"


def test_a_shop_closed_every_day_has_no_next_opening_and_says_so_at_once():
    answers = []
    worker = threading.Thread(target=lambda: answers.append(shop("Mon-Sun closed").next_opening(at("2027-03-10", "12:00"))),
                              daemon=True)
    worker.start()
    worker.join(10)
    assert not worker.is_alive(), "asking for the next opening of a shop closed every day did not end in 10 s"
    assert answers == [None], answers


def test_a_second_before_closing_is_still_open():
    assert shop(WEEK).is_open(at("2027-03-10", "17:29:59")) is True


def test_at_the_start_of_the_lunch_break_the_next_opening_is_after_lunch():
    week = shop(LUNCH)
    assert week.is_open(at("2027-03-10", "12:00")) is False
    assert week.next_opening(at("2027-03-10", "12:00")) == at("2027-03-10", "13:00")
    assert week.next_opening(at("2027-03-10", "12:40")) == at("2027-03-10", "13:00")


def test_before_opening_on_an_open_day_the_next_opening_is_that_morning():
    assert shop(WEEK).next_opening(at("2027-03-10", "07:00")) == at("2027-03-10", "09:00")


def test_several_holidays_in_a_row_are_all_skipped():
    days = [at(day, "00:00").date() for day in ("2027-03-11", "2027-03-12", "2027-03-15")]
    week = shop("Mon-Fri 09:00-17:30", holidays=days)
    assert week.next_opening(at("2027-03-10", "20:00")) == at("2027-03-16", "09:00")
    assert week.is_open(at("2027-03-15", "10:00")) is False
