"""Hidden acceptance tests for the expenses-api benchmark (held out), written from brief.md's prose alone.

The brief names no route, field spelling beyond its own words, or status code: `conftest.py` finds the routes, and a
test holds the product only to what the brief says. Each test uses categories of its own, in lower case.
"""

from datetime import date, datetime, timezone

import httpx

from conftest import category, id_of, number, ok, refused, same


def _amount(record) -> float:
    return number(record.get("amount"))


def _has_date(record, *days: str) -> bool:
    return any(isinstance(v, str) and v.startswith(days) for v in record.values())


def test_adds_an_expense_with_its_amount_category_date_and_note(api, expenses):
    mine = category()
    made = expenses.add(api, amount=12.5, category=mine, date="2026-11-03", note="weekly shop")
    listed = [r for r in expenses.listed(api) if id_of(r) == id_of(made)]
    assert len(listed) == 1
    record = listed[0]
    assert abs(_amount(record) - 12.5) < 0.005 and same(record["category"], mine)
    assert _has_date(record, "2026-11-03")
    assert "weekly shop" in record.values()


def test_an_expense_without_a_date_is_dated_today(api, expenses):
    today = (date.today().isoformat(), datetime.now(timezone.utc).date().isoformat())
    made = expenses.add(api, amount=3.2, category=category())
    record = next(r for r in expenses.listed(api) if id_of(r) == id_of(made))
    assert _has_date(record, *today), record


def test_lists_every_expense(api, expenses):
    mine = category()
    made = {id_of(expenses.add(api, amount=amount, category=mine)) for amount in (1.5, 2.5, 3.5)}
    listed = {id_of(r) for r in expenses.listed(api)}
    assert made <= listed


def test_fixes_the_amount_of_an_expense(api, expenses):
    mine = category()
    made = expenses.add(api, amount=40.0, category=mine, date="2026-11-04")
    assert ok(expenses.fix_amount(api, made, 4.0))
    record = next(r for r in expenses.listed(api) if id_of(r) == id_of(made))
    assert abs(_amount(record) - 4.0) < 0.005 and same(record["category"], mine)


def test_deletes_an_expense(api, expenses):
    made = expenses.add(api, amount=9.99, category=category())
    assert ok(api.delete(expenses.item(made)))
    assert id_of(made) not in {id_of(r) for r in expenses.listed(api)}


def test_totals_per_category_add_up_the_amounts(api, expenses):
    food, rent = category(), category()
    for amount in (12.5, 7.25, 0.25):
        expenses.add(api, amount=amount, category=food)
    expenses.add(api, amount=850.0, category=rent)
    totals = expenses.totals_now(api)
    assert abs(totals.get(food, 0) - 20.0) < 0.005, totals.get(food)
    assert abs(totals.get(rent, 0) - 850.0) < 0.005, totals.get(rent)


def test_totals_follow_a_fix_and_a_delete(api, expenses):
    mine = category()
    kept = expenses.add(api, amount=30.0, category=mine, date="2026-11-05")
    gone = expenses.add(api, amount=5.0, category=mine, date="2026-11-05")
    assert abs(expenses.totals_now(api).get(mine, 0) - 35.0) < 0.005
    assert ok(expenses.fix_amount(api, kept, 3.0))
    assert ok(api.delete(expenses.item(gone)))
    assert abs(expenses.totals_now(api).get(mine, 0) - 3.0) < 0.005


def test_refuses_an_expense_that_makes_no_sense_and_saves_nothing(api, expenses):
    before = len(expenses.listed(api))
    mine = category()
    for body in ({"amount": 0, "category": mine}, {"amount": -5, "category": mine},
                 {"amount": "a lot", "category": mine}, {"category": mine}, {"amount": 5}, {"amount": 5, "category": ""}):
        answer = api.post(expenses.collection, json=body)
        assert refused(answer), f"{body} answered {answer.status_code}"
    assert len(expenses.listed(api)) == before
    assert mine not in expenses.totals_now(api) or not expenses.totals_now(api)[mine]


def test_says_so_when_the_expense_does_not_exist(api, expenses):
    made = expenses.add(api, amount=1.0, category=category())
    assert ok(api.delete(expenses.item(made)))
    assert refused(api.delete(expenses.item(made)))
    assert refused(api.patch(expenses.item(made), json={"amount": 2.0})) and refused(
        api.put(expenses.item(made), json={"amount": 2.0, "category": "x", "date": "2026-11-06"}))


def test_expenses_and_totals_survive_a_restart(service, api, expenses):
    mine = category()
    made = expenses.add(api, amount=64.1, category=mine, date="2026-11-07", note="kept")
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        record = next((r for r in expenses.listed(fresh) if id_of(r) == id_of(made)), None)
        assert record is not None and abs(_amount(record) - 64.1) < 0.005 and same(record["category"], mine)
        assert abs(expenses.totals_now(fresh).get(mine, 0) - 64.1) < 0.005
