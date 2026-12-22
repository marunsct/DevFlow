"""Capability tests for openhours-lib (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The library is asked as for the hidden tests (`conftest.py`); the week used is that of Monday 8 March
2027. Proven both ways by `scripts/bench/check_added_tests.py openhours-lib` (`capability-breaks.json`).
"""

import threading

from conftest import at, refuses, shop

WEEK = "Mon-Fri 09:00-17:30; Sat 10:00-14:00"
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DATES = ("2027-03-08", "2027-03-09", "2027-03-10", "2027-03-11", "2027-03-12", "2027-03-13", "2027-03-14")


def test_each_of_the_seven_days_written_alone_opens_that_day_only():
    """The hidden set names days in ranges and a few alone; here every day of the week is named alone in turn.

    Brief: "Days not mentioned are closed"
    """
    for name, day in zip(DAYS, DATES):
        week = shop(f"{name} 09:00-17:00")
        assert [d for d in DATES if week.is_open(at(d, "12:00"))] == [day], name


def test_a_shop_open_one_day_a_week_next_opens_a_week_later():
    """A search that gives up after a few days, or never wraps from Sunday to Monday, misses these.

    Brief: "When a shop is closed I also want to know when it next opens"
    """
    assert shop("Mon 09:00-10:00").next_opening(at("2027-03-08", "11:00")) == at("2027-03-15", "09:00")
    assert shop("Mon 09:00-10:00").next_opening(at("2027-03-14", "23:00")) == at("2027-03-15", "09:00")
    assert shop("Sat 10:00-14:00").next_opening(at("2027-03-13", "15:00")) == at("2027-03-20", "10:00")


def test_asked_on_a_holiday_morning_the_next_opening_is_not_that_morning():
    """The hidden set asks the evening before the holiday; here the question is asked on the holiday itself.

    Brief: "Each shop has a list of holiday dates when it stays closed all day, and those count for every question."
    """
    week = shop(WEEK, holidays=[at("2027-03-11", "00:00").date()])
    assert week.next_opening(at("2027-03-11", "07:00")) == at("2027-03-12", "09:00")
    assert week.next_opening(at("2027-03-11", "12:00")) == at("2027-03-12", "09:00")


def test_a_holiday_on_the_only_open_day_puts_the_next_opening_two_weeks_on():
    """A search bounded by one week (seven or eight days) answers None, or the holiday itself, here.

    Brief: "Each shop has a list of holiday dates when it stays closed all day, and those count for every question."
    """
    week = shop("Mon 09:00-10:00", holidays=[at("2027-03-15", "00:00").date()])
    assert week.next_opening(at("2027-03-08", "11:00")) == at("2027-03-22", "09:00")


def test_a_lunch_break_written_with_loose_spacing_reads_the_same():
    """The hidden spacing test has no lunch break; here the comma between the stretches is spaced every way.

    Brief: "People type these by hand, so allow small differences in spacing and capital letters, and hours like `9:00`."
    """
    for text in ("Wed 09:00-12:00,13:00-18:00", "Wed 09:00-12:00 ,13:00-18:00", "Wed 09:00-12:00 , 13:00-18:00",
                 "wed 9:00 - 12:00,  13:00 - 18:00", "WED 09:00-12:00, 13:00-18:00 "):
        week = shop(text)
        assert week.is_open(at("2027-03-10", "11:00")) is True, text
        assert week.is_open(at("2027-03-10", "12:30")) is False, text
        assert week.is_open(at("2027-03-10", "17:00")) is True, text


def test_a_wrong_part_anywhere_in_the_week_is_refused():
    """The hidden set's wrong weeks are wrong in their only part; here the wrong part follows right ones.

    Brief: "If the hours make no sense, like `Mon 25:00-26:00`, a day that doesn't exist, or a closing time before the
    opening time, raise a ValueError."
    """
    for wrong in ("Mon-Fri 09:00-17:30; Sat 14:00-10:00", "Wed 09:00-12:00, 13:00-11:00",
                  "Mon-Fri 09:00-17:30; Sun 08:00-25:00", "Mon-Fri 09:00-17:30; Moonday 10:00-12:00",
                  "Mon-Fri 09:00-17:30; Sat 10:00-14:75"):
        assert refuses(wrong), f"{wrong!r} was taken"


def test_hours_running_past_midnight_are_refused():
    """A reader that carries late hours over into the next morning takes these.

    Brief: "and never past midnight ... a closing time before the opening time, raise a ValueError"
    """
    for wrong in ("Fri 20:00-02:00", "Sat 22:00-01:30", "Mon-Fri 18:00-00:30"):
        assert refuses(wrong), f"{wrong!r} was taken"


def _next_opening_within_ten_seconds(text: str):
    answers = []
    worker = threading.Thread(target=lambda: answers.append(shop(text).next_opening(at("2027-03-10", "12:00"))),
                              daemon=True)
    worker.start()
    worker.join(10)
    assert not worker.is_alive(), f"asking for the next opening of {text!r} did not end in 10 s"
    return answers


def test_every_day_written_closed_in_parts_has_no_next_opening():
    """The quality set writes `Mon-Sun closed`; here the closed week is written day by day and in two ranges.

    Brief: "A shop being renovated has every day closed; then there is no next opening, so return None rather than
    search forever."
    """
    for text in ("Mon closed; Tue closed; Wed closed; Thu closed; Fri closed; Sat closed; Sun closed",
                 "Mon-Fri closed; Sat-Sun closed"):
        assert _next_opening_within_ten_seconds(text) == [None], text
