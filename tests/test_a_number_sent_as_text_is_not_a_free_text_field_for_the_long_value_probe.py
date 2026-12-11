"""A field that holds a quantity is not free text, so the long-value probe never sends it a long text.

Measured on a held-out expense-tracking run: all ten hidden tests and every edge passed, yet the release called it not
deliverable because the probe sent a 19,599-character text as the `amount` of an expense (an example body gave the
amount as the text "12.50") and the product, rightly, refused it. A refusal of a number field to a text is no fault.
"""
import pytest

from app.acceptance.round_trip_probe import free_text_fields


@pytest.mark.parametrize("name", ["amount", "price", "total_cost", "qty", "balance"])
def test_a_field_named_for_a_quantity_is_not_free_text(name):
    assert free_text_fields({name: "hello", "note": "lunch"}) == ["note"]


@pytest.mark.parametrize("value", ["12.50", "7", "-3", "1,250.75", ".5", "1e3"])
def test_a_field_holding_only_a_number_is_not_free_text_whatever_it_is_called(value):
    assert free_text_fields({"value": value, "description": "lunch"}) == ["description"]


def test_words_that_contain_digits_stay_free_text():
    assert free_text_fields({"description": "Room 12 at 3pm", "title": "7 days"}) == ["description", "title"]


def test_a_date_is_not_free_text():
    """The same held-out finding in a pantry service: a best-before date sent 19,599 characters was refused, rightly."""
    assert free_text_fields({"best_before": "2026-03-14", "name": "Milk"}) == ["name"]
    assert free_text_fields({"when": "2026-03-14T09:30:00Z", "note": "x"}) == ["note"]


def test_a_value_the_brief_lists_among_alternatives_is_not_free_text():
    brief = ["Each item is kept in the fridge, the freezer or the pantry, nowhere else."]
    assert free_text_fields({"location": "fridge", "name": "Milk"}, brief) == ["name"]
    assert free_text_fields({"location": "fridge", "name": "Milk"}) == ["location", "name"]  # no brief: no way to know
    assert free_text_fields({"name": "milk"}, brief) == ["name"]  # a word the brief does not list among alternatives
