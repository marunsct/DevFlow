"""Capability tests for expenses-api (combined plan 2026-12-22, item 6), written from brief.md's prose alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The routes are found by `conftest.py` (the hidden set's file unchanged), each test uses categories of
its own in lower case, and a refusal or "does not exist" is any 4xx answer. Proven both ways by
`scripts/bench/check_added_tests.py expenses-api` (`capability-breaks.json`).
"""

import httpx

from conftest import DATE_FIELDS, amount_of, category, id_of, ok, refused, same


def _record(api, expenses, made):
    return next((r for r in expenses.listed(api) if id_of(r) == id_of(made)), None)


def _has_date(record, day: str) -> bool:
    return any(isinstance(v, str) and v.startswith(day) for v in record.values())


def test_a_fix_to_an_amount_that_makes_no_sense_is_refused_and_changes_nothing(api, expenses):
    """The hidden tests hold adding to these refusals; a fix is held to them as well, and its refusal saves nothing.

    Brief: "An amount of zero or less makes no sense, so refuse it, and the same for an expense ... with an amount
    that isn't a number. When something is refused, nothing should be saved."
    """
    mine = category()
    made = expenses.add(api, amount=20.0, category=mine, date="2026-11-08")
    for amount in (0, -4.5, "lots"):
        answer = expenses.fix_amount(api, made, amount)
        assert refused(answer), f"a fix to {amount!r} answered {answer.status_code}"
    record = _record(api, expenses, made)
    assert record is not None and abs(amount_of(record) - 20.0) < 0.005, record
    assert abs(expenses.totals_now(api).get(mine, 0) - 20.0) < 0.005


def test_an_amount_that_is_not_a_number_in_any_form_is_refused_and_saves_nothing(api, expenses):
    """JSON's true is a number to Python (True == 1), and null, a list or an object are not amounts either.

    Brief: "An amount of zero or less makes no sense, so refuse it, and the same for an expense ... with an amount
    that isn't a number. When something is refused, nothing should be saved."
    """
    before = len(expenses.listed(api))
    mine = category()
    for amount in (True, None, [5], {"euros": 5}, ""):
        answer = api.post(expenses.collection, json={"amount": amount, "category": mine})
        assert refused(answer), f"amount {amount!r} answered {answer.status_code}"
    assert len(expenses.listed(api)) == before
    assert not expenses.totals_now(api).get(mine)


def test_an_expense_whose_category_is_null_is_refused_and_saves_nothing(api, expenses):
    """JSON's null is no category at all, the same as leaving the field out.

    Brief: "and the same for an expense without a category"
    """
    before = len(expenses.listed(api))
    answer = api.post(expenses.collection, json={"amount": 6.5, "category": None, "note": "no category"})
    assert refused(answer), answer.status_code
    assert len(expenses.listed(api)) == before
    assert "none" not in expenses.totals_now(api) and "null" not in expenses.totals_now(api)


def test_a_fix_to_the_category_moves_the_amount_between_the_totals(api, expenses):
    """An expense typed under the wrong category is fixed; both categories' totals follow at once.

    Brief: "Those totals must always match the expenses as they are now, after any fix or delete."
    """
    wrong, right = category(), category()
    made = expenses.add(api, amount=11.0, category=wrong, date="2026-11-09")
    expenses.add(api, amount=2.0, category=wrong, date="2026-11-09")
    answer = api.patch(expenses.item(made), json={"category": right})
    if not ok(answer):
        whole = {k: v for k, v in made.items() if k in ("note", *DATE_FIELDS)}
        answer = api.put(expenses.item(made), json={**whole, "category": right, "amount": 11.0})
    assert ok(answer), f"{answer.status_code} {answer.text[:300]}"
    record = _record(api, expenses, made)
    assert record is not None and same(record["category"], right), record
    totals = expenses.totals_now(api)
    assert abs(totals.get(wrong, 0) - 2.0) < 0.005, totals.get(wrong)
    assert abs(totals.get(right, 0) - 11.0) < 0.005, totals.get(right)


def test_an_expense_that_never_existed_cannot_be_fixed_or_deleted(api, expenses):
    """An id that was never given, a number or not, is "does not exist" (not a server error), and nothing changes.

    Brief: "If we try to change or delete an expense that doesn't exist, tell us so instead of pretending it worked."
    """
    before = len(expenses.listed(api))
    for key in ("987654321", "no-such-expense"):
        path = f"{expenses.collection}/{key}"
        for answer in (api.patch(path, json={"amount": 2.0}),
                       api.put(path, json={"amount": 2.0, "category": category(), "date": "2026-11-10"}),
                       api.delete(path)):
            assert refused(answer), f"{answer.request.method} {path} answered {answer.status_code}"
    assert len(expenses.listed(api)) == before


def test_a_note_and_a_date_are_still_there_after_a_restart(service, api, expenses):
    """The hidden restart test reads the amount and the category back; everything is the note and the date as well.

    Brief: "Everything has to still be there after the service is restarted."
    """
    mine = category()
    made = expenses.add(api, amount=15.75, category=mine, date="2026-10-21", note="birthday cake")
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        record = _record(fresh, expenses, made)
    assert record is not None, "the expense is gone after a restart"
    assert _has_date(record, "2026-10-21"), record
    assert "birthday cake" in record.values(), record


def test_a_fix_and_a_delete_are_still_there_after_a_restart(service, api, expenses):
    """A service that saves a new expense but keeps a fix or a delete only in memory undoes them on a restart.

    Brief: "Everything has to still be there after the service is restarted."
    """
    mine = category()
    fixed = expenses.add(api, amount=50.0, category=mine, date="2026-11-11")
    gone = expenses.add(api, amount=8.0, category=mine, date="2026-11-11")
    assert ok(expenses.fix_amount(api, fixed, 5.0))
    assert ok(api.delete(expenses.item(gone)))
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        listed = {id_of(r): r for r in expenses.listed(fresh)}
        totals = expenses.totals_now(fresh)
    assert id_of(gone) not in listed, "a deleted expense is back after a restart"
    assert id_of(fixed) in listed and abs(amount_of(listed[id_of(fixed)]) - 5.0) < 0.005, listed.get(id_of(fixed))
    assert abs(totals.get(mine, 0) - 5.0) < 0.005, totals.get(mine)
