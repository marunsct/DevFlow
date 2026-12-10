"""Hidden acceptance tests for the pantry-api benchmark (held out), written from brief.md's prose alone.

The brief names no route, field spelling beyond its own words, or status code: `conftest.py` finds the routes, and a
test holds the product only to what the brief says. Each test uses names of its own; the summary is read as a change
from before the test, since the three places are shared by every test.
"""

import httpx

from conftest import id_of, name_of, names_in, ok, place_of, quantity_of, refused, thing


def test_adds_an_item_with_its_name_quantity_place_and_best_before_date(api, pantry):
    name = thing()
    made = pantry.add(api, name=name, quantity=3, location="fridge", **{pantry.best_before_key: "2027-01-15"})
    record = pantry.record(api, made)
    assert record is not None, "the item added is not listed"
    assert name_of(record) == name and quantity_of(record) == 3 and place_of(record) == "fridge"
    assert any(isinstance(v, str) and v.startswith("2027-01-15") for v in record.values()), record


def test_adding_what_is_already_in_that_place_adds_to_its_quantity(api, pantry):
    name = thing()
    pantry.add(api, name=name, quantity=2, location="fridge")
    pantry.add(api, name=name, quantity=1, location="fridge")
    in_the_fridge = [r for r in pantry.named(api, name) if place_of(r) == "fridge"]
    assert len(in_the_fridge) == 1, in_the_fridge
    assert quantity_of(in_the_fridge[0]) == 3
    pantry.add(api, name=name, quantity=1, location="freezer")
    assert sorted(place_of(r) for r in pantry.named(api, name)) == ["freezer", "fridge"]


def test_changes_the_quantity_of_an_item(api, pantry):
    made = pantry.add(api, name=thing(), quantity=6, location="pantry")
    assert ok(pantry.set_quantity(api, made, 2))
    record = pantry.record(api, made)
    assert record is not None and quantity_of(record) == 2 and place_of(record) == "pantry"


def test_deletes_an_item(api, pantry):
    made = pantry.add(api, name=thing(), quantity=1, location="freezer")
    assert ok(api.delete(pantry.item(made)))
    assert pantry.record(api, made) is None


def test_lists_only_what_is_kept_in_one_place(api, pantry):
    frozen, shelved = thing(), thing()
    pantry.add(api, name=frozen, quantity=2, location="freezer")
    pantry.add(api, name=shelved, quantity=2, location="pantry")
    names = names_in(pantry.in_place(api, "freezer"))
    assert frozen in names and shelved not in names
    names = names_in(pantry.in_place(api, "pantry"))
    assert shelved in names and frozen not in names


def test_the_shopping_list_holds_what_has_run_out(api, pantry):
    gone, kept = thing(), thing()
    gone_item = pantry.add(api, name=gone, quantity=0, location="pantry")
    kept_item = pantry.add(api, name=kept, quantity=4, location="pantry")
    names = names_in(pantry.shopping_list(api))
    assert gone in names and kept not in names
    assert ok(pantry.set_quantity(api, kept_item, 0)) and ok(pantry.set_quantity(api, gone_item, 5))
    names = names_in(pantry.shopping_list(api))
    assert kept in names and gone not in names


def test_the_summary_counts_what_each_place_keeps_and_what_has_run_out(api, pantry):
    before = pantry.summary(api)
    milk = pantry.add(api, name=thing(), quantity=3, location="fridge")
    butter = pantry.add(api, name=thing(), quantity=0, location="fridge")
    pantry.add(api, name=thing(), quantity=1, location="pantry")
    after = pantry.summary(api)
    assert after["fridge"]["kept"] - before["fridge"]["kept"] == 2
    assert after["fridge"]["out"] - before["fridge"]["out"] == 1
    assert after["pantry"]["kept"] - before["pantry"]["kept"] == 1
    assert after["pantry"]["out"] - before["pantry"]["out"] == 0
    assert after["freezer"] == before["freezer"]
    assert ok(pantry.set_quantity(api, milk, 0)) and ok(api.delete(pantry.item(butter)))
    now = pantry.summary(api)
    assert now["fridge"]["kept"] - before["fridge"]["kept"] == 1
    assert now["fridge"]["out"] - before["fridge"]["out"] == 1


def test_refuses_an_item_that_makes_no_sense_and_saves_nothing(api, pantry):
    before = len(pantry.listed(api))
    name = thing()
    for wrong in ({"name": name, "quantity": -1, "location": "fridge"},
                  {"name": name, "quantity": "lots", "location": "fridge"},
                  {"name": name, "quantity": 1, "location": "garage"},
                  {"quantity": 1, "location": "fridge"},
                  {"name": "", "quantity": 1, "location": "fridge"}):
        answer = api.post(pantry.collection, json=wrong)
        assert refused(answer), f"{wrong} answered {answer.status_code}"
    assert len(pantry.listed(api)) == before
    assert not pantry.named(api, name)


def test_says_so_when_the_item_does_not_exist(api, pantry):
    made = pantry.add(api, name=thing(), quantity=1, location="pantry")
    assert ok(api.delete(pantry.item(made)))
    assert refused(api.delete(pantry.item(made)))
    assert refused(api.patch(pantry.item(made), json={"quantity": 2}))
    assert refused(api.put(pantry.item(made), json={"name": name_of(made), "quantity": 2, "location": "pantry"}))


def test_items_survive_a_restart(service, api, pantry):
    name = thing()
    made = pantry.add(api, name=name, quantity=7, location="freezer")
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        record = next((r for r in pantry.listed(fresh) if id_of(r) == id_of(made)), None)
        assert record is not None and name_of(record) == name
        assert quantity_of(record) == 7 and place_of(record) == "freezer"
