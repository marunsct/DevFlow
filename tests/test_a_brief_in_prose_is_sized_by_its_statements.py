"""A brief written as plain prose is sized by what it says, not counted as zero criteria (owner, 2026-12-04).

Measured before: the fit check sized a brief by its numbered criteria alone, and a prose brief lists none, so every
prose brief - the three small customer briefs and one that asked for a whole shop alike - measured 0 criteria and
could never be past the envelope for its size. Prose is now sized by its statements (sentences and list items),
against the same bands; a prose brief too short to size says its size was not measured rather than looking small.
"""
from __future__ import annotations

import pytest

from app.graph import run_fit

SMALL_PROSE = """# Plant watering log

I keep forgetting when I last watered my plants, so I'd like a small service my phone can call over HTTP with JSON.
Each plant has a name and how many days it can go without water. I want to add a plant, rename one and remove one.
When I water a plant, record the day. Show me the plants that are due today, the most overdue first. A plant without a
name makes no sense, so refuse it. The same goes for a number of days that is zero or less. When something is refused,
nothing should be saved. If I name a plant that does not exist, tell me so. Everything must still be there after a
restart. No logins: it only runs at home. Python, please.
"""

#: Thirty-five things a shop must do, one sentence each: past anything measured here (30).
LARGE_PROSE = "# A shop\n\n" + " ".join(
    f"The shop must let a customer manage their {thing}." for thing in (
        "basket", "orders", "returns", "addresses", "payment cards", "wish list", "reviews", "questions",
        "coupons", "gift cards", "subscriptions", "invoices", "refunds", "messages", "alerts", "loyalty points",
        "saved searches", "recently viewed items", "comparisons", "store pickups", "delivery slots", "receipts",
        "warranty claims", "repairs", "trade-ins", "price alerts", "referrals", "family members", "devices",
        "privacy choices", "language", "currency", "newsletters", "support chats", "account deletion")) + "\n"


def test_a_small_prose_brief_is_sized_by_its_sentences_and_stays_inside_the_envelope():
    fit = run_fit.assess(SMALL_PROSE, tier="standard")

    assert fit["measures"]["statements"] == 12
    assert "12 statements in prose" in fit["size"]
    assert fit["verdict"] != "red"
    assert not any("statements" in reason for reason in fit["reasons"])


def test_a_prose_brief_past_anything_measured_is_red_for_its_size():
    fit = run_fit.assess(LARGE_PROSE, tier="standard")

    assert fit["verdict"] == "red"
    assert any("35 statements in prose" in reason for reason in fit["reasons"])
    assert run_fit.needs_confirmation(fit)


def test_a_prose_brief_too_short_to_size_says_its_size_was_not_measured():
    fit = run_fit.assess("# A shop\n\nBuild an online shop like the big ones. It should be fast.\n", tier="standard")

    assert fit["size"].startswith("size not measured")
    assert "size not measured" in run_fit.opening_line(fit).lower()
    assert not any("statements" in reason for reason in fit["reasons"])


def test_a_brief_that_lists_its_criteria_is_still_sized_by_them():
    listed = "# Records\n\n## Features\n" + "".join(f"- Keep record {n}\n" for n in range(1, 13))

    assert run_fit.assess(listed, tier="standard")["size"] == "12 numbered acceptance criteria"


@pytest.mark.parametrize("text, statements", [
    ("One sentence. Two sentences! Three?", 3),
    ("- an item\n- another item\n1. a numbered one\n", 3),
    ("# A heading\n\nA sentence that runs\nover two lines.\n", 1),
    ("Before.\n\n```\nprint('not said')\nprint('nor this')\n```\n\nAfter.", 2),
    ("Use a short form, e.g. a name and a day. Then stop.", 2),
    ("| Name | Days |\n|---|---|\n| fern | 3 |\n| cactus | 20 |\n", 3),
], ids=["sentences", "list items", "headings and wrapped lines", "fenced code", "abbreviation", "table rows"])
def test_the_statements_of_a_brief_are_its_sentences_and_list_items(text, statements):
    assert run_fit.statements_of(text) == statements


def test_the_preview_shows_what_the_size_was_measured_by(client):
    fit = client.post("/api/runs/preview", json={"brief": SMALL_PROSE}).json()["fit"]

    assert "12 statements in prose" in fit["size"]
