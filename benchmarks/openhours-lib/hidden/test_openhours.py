"""Hidden acceptance tests for the openhours-lib benchmark (held out), written from brief.md's prose alone.

The brief names the package and the three questions; `conftest.py` finds how the product is asked them. The week used
is that of Monday 8 March 2027.
"""

from conftest import at, refuses, shop

WEEK = "Mon-Fri 09:00-17:30; Sat 10:00-14:00"
LUNCH = "Mon-Tue 09:00-17:30; Wed 09:00-12:00, 13:00-18:00; Thu-Fri 09:00-17:30"


def test_open_during_its_hours_and_closed_before_and_after():
    week = shop(WEEK)
    assert week.is_open(at("2027-03-10", "12:00")) is True
    assert week.is_open(at("2027-03-10", "08:00")) is False
    assert week.is_open(at("2027-03-10", "18:00")) is False
    assert week.is_open(at("2027-03-13", "11:00")) is True
    assert week.is_open(at("2027-03-13", "15:00")) is False


def test_open_from_the_opening_minute_until_just_before_the_closing_minute():
    week = shop(WEEK)
    assert week.is_open(at("2027-03-10", "09:00")) is True
    assert week.is_open(at("2027-03-10", "08:59")) is False
    assert week.is_open(at("2027-03-10", "17:29")) is True
    assert week.is_open(at("2027-03-10", "17:30")) is False


def test_every_day_of_a_range_is_open_and_days_not_named_are_closed():
    week = shop("Tue-Thu 10:00-16:00; Sun closed")
    for day in ("2027-03-09", "2027-03-10", "2027-03-11"):
        assert week.is_open(at(day, "12:00")) is True, day
    for day in ("2027-03-08", "2027-03-12", "2027-03-13", "2027-03-14"):
        assert week.is_open(at(day, "12:00")) is False, day


def test_a_lunch_break_is_closed():
    week = shop(LUNCH)
    assert week.is_open(at("2027-03-10", "11:59")) is True
    assert week.is_open(at("2027-03-10", "12:00")) is False
    assert week.is_open(at("2027-03-10", "12:30")) is False
    assert week.is_open(at("2027-03-10", "13:00")) is True
    assert week.is_open(at("2027-03-10", "17:45")) is True
    assert week.is_open(at("2027-03-09", "12:30")) is True


def test_the_next_opening_after_closing_time_is_the_next_morning():
    assert shop(WEEK).next_opening(at("2027-03-10", "20:00")) == at("2027-03-11", "09:00")


def test_the_next_opening_skips_the_days_the_shop_is_closed():
    week = shop(WEEK)
    assert week.next_opening(at("2027-03-12", "18:00")) == at("2027-03-13", "10:00")
    assert week.next_opening(at("2027-03-13", "15:00")) == at("2027-03-15", "09:00")


def test_the_next_closing_is_the_end_of_the_stretch_it_is_open_in():
    week = shop(LUNCH)
    assert week.next_closing(at("2027-03-10", "10:00")) == at("2027-03-10", "12:00")
    assert week.next_closing(at("2027-03-10", "14:00")) == at("2027-03-10", "18:00")
    assert week.next_closing(at("2027-03-09", "10:00")) == at("2027-03-09", "17:30")


def test_a_holiday_is_closed_all_day_and_the_next_opening_skips_it():
    week = shop(WEEK, holidays=[at("2027-03-11", "00:00").date()])
    assert week.is_open(at("2027-03-11", "12:00")) is False
    assert week.is_open(at("2027-03-10", "12:00")) is True
    assert week.next_opening(at("2027-03-10", "20:00")) == at("2027-03-12", "09:00")


def test_small_differences_in_spacing_capitals_and_hours_read_the_same():
    week = shop("mon-fri 9:00-17:30;sat  10:00 - 14:00 ; SUN Closed")
    assert week.is_open(at("2027-03-10", "09:30")) is True
    assert week.is_open(at("2027-03-10", "17:30")) is False
    assert week.is_open(at("2027-03-13", "13:00")) is True
    assert week.is_open(at("2027-03-14", "12:00")) is False


def test_hours_that_make_no_sense_raise_a_value_error():
    assert not refuses(WEEK), "right hours were refused"
    for wrong in ("Mon 25:00-26:00", "Funday 09:00-17:00", "Mon 17:00-09:00", "Mon-Fri 09:00-17:61"):
        assert refuses(wrong), f"{wrong!r} was taken"
