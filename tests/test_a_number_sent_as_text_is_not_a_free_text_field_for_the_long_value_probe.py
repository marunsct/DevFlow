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
