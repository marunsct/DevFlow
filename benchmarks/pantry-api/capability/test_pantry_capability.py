"""Capability tests for pantry-api (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The routes are found by `conftest.py` as for the hidden tests; each test uses names of its own, and the
summary is read as a change from before the test. Proven both ways by `scripts/bench/check_added_tests.py pantry-api`
(`capability-breaks.json`).
"""

import httpx

from conftest import ok, place_of, quantity_of, refused, thing


def test_an_item_with_no_place_or_a_place_not_one_of_the_three_is_refused(api, pantry):
    """The hidden set refuses one made-up place; here the place is missing, empty, of another type or another room.

    Brief: "a location, which is the fridge, the freezer or the pantry and nothing else"
    """
    name = thing()
    for wrong in ({"name": name, "quantity": 1},
                  {"name": name, "quantity": 1, "location": None},
                  {"name": name, "quantity": 1, "location": ""},
                  {"name": name, "quantity": 1, "location": "cellar"},
                  {"name": name, "quantity": 1, "location": 1},
                  {"name": name, "quantity": 1, "location": ["fridge"]}):
        answer = api.post(pantry.collection, json=wrong)
        assert refused(answer), f"{wrong} answered {answer.status_code}"
    assert not pantry.named(api, name)


def test_a_name_of_only_spaces_or_not_text_is_refused(api, pantry):
    """The hidden set refuses a missing and an empty name; a name of spaces, or none at all, is no name either.

    Brief: "Refuse anything that makes no sense, like no name"
    """
    before = len(pantry.listed(api))
    for wrong in ({"name": "   ", "quantity": 1, "location": "pantry"},
                  {"name": None, "quantity": 1, "location": "pantry"},
                  {"name": ["rice"], "quantity": 1, "location": "pantry"}):
        answer = api.post(pantry.collection, json=wrong)
        assert refused(answer), f"{wrong} answered {answer.status_code}"
    assert len(pantry.listed(api)) == before


def test_a_quantity_that_is_not_a_whole_number_is_refused(api, pantry):
    """A true or false passes a check that a quantity is a whole number in many languages; JSON's booleans are not.

    Brief: "a quantity (a whole number; 0 means we have run out but want to remember it)"
    """
    name = thing()
    for wrong in (True, False, [2], {"count": 2}):
        answer = api.post(pantry.collection, json={"name": name, "quantity": wrong, "location": "pantry"})
        assert refused(answer), f"quantity {wrong!r} answered {answer.status_code}"
    assert not pantry.named(api, name)


def test_a_refused_addition_to_an_item_already_there_changes_nothing(api, pantry):
    """A product that merges before it checks adds the wrong quantity to the item already kept.

    Brief: "Refuse anything that makes no sense, like no name, a negative quantity or a place we don't have, and save
    nothing then."
    """
    name = thing()
    pantry.add(api, name=name, quantity=3, location="pantry")
    for wrong in (-1, -5, "lots", 1.5):
        answer = api.post(pantry.collection, json={"name": name, "quantity": wrong, "location": "pantry"})
        assert refused(answer), f"quantity {wrong!r} answered {answer.status_code}"
    kept = pantry.named(api, name)
    assert len(kept) == 1 and quantity_of(kept[0]) == 3, kept


def test_a_change_to_a_quantity_that_is_not_a_whole_number_is_refused_and_changes_nothing(api, pantry):
    """The quality set refuses a negative change; here the new quantity is a word or a fraction.

    Brief: "Refuse anything that makes no sense, like no name, a negative quantity or a place we don't have, and save
    nothing then."
    """
    made = pantry.add(api, name=thing(), quantity=4, location="fridge")
    for wrong in ("lots", 2.5):
        assert all(refused(answer) for answer in pantry.changes(api, made, wrong)), wrong
        assert quantity_of(pantry.record(api, made)) == 4, wrong


def test_the_same_name_in_two_places_is_changed_and_deleted_alone(api, pantry):
    """The hidden set lists the two; here a change and a delete of one leave the other as it was.

    Brief: "The same name in two places is two items."
    """
    name = thing()
    cold = pantry.add(api, name=name, quantity=2, location="fridge")
    pantry.add(api, name=name, quantity=5, location="pantry")
    assert ok(pantry.set_quantity(api, cold, 0))
    there = {place_of(r): quantity_of(r) for r in pantry.named(api, name)}
    assert there == {"fridge": 0, "pantry": 5}, there
    assert ok(pantry.delete(api, pantry.record(api, cold)))
    there = {place_of(r): quantity_of(r) for r in pantry.named(api, name)}
    assert there == {"pantry": 5}, there


def test_changes_and_deletes_are_still_there_after_a_restart(service, api, pantry):
    """The hidden set restarts after an addition; a product that saves only what is added loses these.

    Brief: "Everything must still be there after a restart."
    """
    changed = pantry.add(api, name=thing(), quantity=6, location="pantry")
    gone = pantry.add(api, name=thing(), quantity=2, location="freezer")
    assert ok(pantry.set_quantity(api, changed, 1))
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        record = pantry.record(fresh, changed)
        assert record is not None and quantity_of(record) == 1, record
        assert ok(pantry.delete(fresh, pantry.record(fresh, gone)))
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        assert pantry.record(fresh, gone) is None
        assert pantry.record(fresh, changed) is not None


def test_adding_again_after_a_restart_still_adds_to_the_one_item(service, api, pantry):
    """A product that knows what it holds only from what it was told since it started makes a second item here.

    Brief: "If we add something that is already in the same place under the same name, add to its quantity instead of
    making a second one."
    """
    name = thing()
    pantry.add(api, name=name, quantity=2, location="freezer")
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        assert ok(fresh.post(pantry.collection, json={"name": name, "quantity": 3, "location": "freezer"}))
        kept = pantry.named(fresh, name)
        assert len(kept) == 1 and quantity_of(kept[0]) == 5, kept


def test_the_summary_counts_a_thing_added_twice_once_and_follows_a_restock(api, pantry):
    """The hidden summary test adds each thing once and never restocks one.

    Brief: "We'd also like a summary that says, for each of the three places, how many different things are kept there
    and how many of those we have run out of."
    """
    before = pantry.summary(api)
    name = thing()
    pantry.add(api, name=name, quantity=0, location="freezer")
    pantry.add(api, name=name, quantity=0, location="freezer")
    after = pantry.summary(api)
    assert after["freezer"]["kept"] - before["freezer"]["kept"] == 1
    assert after["freezer"]["out"] - before["freezer"]["out"] == 1
    assert ok(pantry.set_quantity(api, pantry.named(api, name)[0], 3))
    now = pantry.summary(api)
    assert now["freezer"]["kept"] - before["freezer"]["kept"] == 1
    assert now["freezer"]["out"] - before["freezer"]["out"] == 0

