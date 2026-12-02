"""Quality tests for the expenses-api benchmark (held out): the brief held to its edges, scored apart from the hidden
tests. Each holds the service to something the brief says or a sensible reader of it expects; the routes are found by
`conftest.py` as for the hidden tests."""

from concurrent.futures import ThreadPoolExecutor

import httpx

from conftest import category, ok, refused


def test_a_body_that_is_not_json_is_refused_and_saves_nothing(api, expenses):
    before = len(expenses.listed(api))
    answer = api.post(expenses.collection, content=b'{"amount": 3, "category": ',
                      headers={"Content-Type": "application/json"})
    assert refused(answer), answer.status_code
    assert len(expenses.listed(api)) == before


def test_cents_add_up_without_drifting(api, expenses):
    mine = category()
    for _ in range(10):
        expenses.add(api, amount=0.1, category=mine)
    expenses.add(api, amount=19.99, category=mine)
    assert abs(expenses.totals_now(api).get(mine, 0) - 20.99) < 0.001


def test_expenses_added_at_once_are_all_counted(api, expenses, service):
    mine = category()

    def add(_):
        with httpx.Client(base_url=service.url, timeout=20, follow_redirects=True) as client:
            return client.post(expenses.collection, json={"amount": 1.25, "category": mine}).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert all(200 <= code < 300 for code in pool.map(add, range(16)))
    assert abs(expenses.totals_now(api).get(mine, 0) - 20.0) < 0.005


def test_a_category_in_any_script_is_kept_as_written(api, expenses):
    mine = f"café ☕ 日本 {category()}"
    expenses.add(api, amount=4.5, category=mine)
    assert any(r.get("category") == mine for r in expenses.listed(api))
    assert abs(expenses.totals_now(api).get(mine.lower(), 0) - 4.5) < 0.005


def test_a_date_that_is_not_a_date_is_refused(api, expenses):
    for day in ("2026-02-30", "someday"):
        answer = api.post(expenses.collection, json={"amount": 2.0, "category": category(), "date": day})
        assert refused(answer), f"{day} answered {answer.status_code}"


def test_a_category_with_no_expenses_left_shows_no_amount(api, expenses):
    mine = category()
    made = expenses.add(api, amount=8.0, category=mine)
    assert ok(api.delete(expenses.item(made)))
    assert not expenses.totals_now(api).get(mine)
