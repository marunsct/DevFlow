"""Quality tests for the pantry-api benchmark (held out): the brief held to its edges, scored apart from the hidden
tests. Each holds the service to something the brief says or a sensible reader of it expects; the routes are found by
`conftest.py` as for the hidden tests."""

from concurrent.futures import ThreadPoolExecutor

import httpx

from conftest import name_of, place_of, quantity_of, refused, thing


def test_a_body_that_is_not_json_is_refused_and_saves_nothing(api, pantry):
    before = len(pantry.listed(api))
    answer = api.post(pantry.collection, content=b'{"name": "rice", "quantity": ',
                      headers={"Content-Type": "application/json"})
    assert refused(answer), answer.status_code
    assert len(pantry.listed(api)) == before


def test_a_quantity_that_is_not_whole_is_refused(api, pantry):
    name = thing()
    answer = api.post(pantry.collection, json={"name": name, "quantity": 1.5, "location": "pantry"})
    assert refused(answer), answer.status_code
    assert not pantry.named(api, name)


def test_a_best_before_date_that_is_not_a_date_is_refused(api, pantry):
    key = pantry.best_before_key
    for day in ("2027-02-30", "next week"):
        answer = api.post(pantry.collection, json={"name": thing(), "quantity": 1, "location": "fridge", key: day})
        assert refused(answer), f"{day} answered {answer.status_code}"


def test_the_same_thing_added_at_once_from_many_places_is_one_item_with_every_unit(api, pantry, service):
    name = thing()

    def add(_):
        with httpx.Client(base_url=service.url, timeout=20, follow_redirects=True) as client:
            return client.post(pantry.collection, json={"name": name, "quantity": 1, "location": "fridge"}).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert all(200 <= code < 300 for code in pool.map(add, range(16)))
    in_the_fridge = [r for r in pantry.named(api, name) if place_of(r) == "fridge"]
    assert len(in_the_fridge) == 1 and quantity_of(in_the_fridge[0]) == 16, in_the_fridge


def test_a_change_to_a_negative_quantity_is_refused_and_changes_nothing(api, pantry):
    made = pantry.add(api, name=thing(), quantity=4, location="freezer")
    assert refused(api.patch(pantry.item(made), json={"quantity": -2}))
    assert refused(api.put(pantry.item(made), json={"name": name_of(made), "quantity": -2, "location": "freezer"}))
    assert quantity_of(pantry.record(api, made)) == 4


def test_a_name_in_any_script_is_kept_as_written(api, pantry):
    name = f"crème fraîche 日本茶 {thing()}"
    made = pantry.add(api, name=name, quantity=1, location="fridge")
    assert name_of(pantry.record(api, made)) == name
