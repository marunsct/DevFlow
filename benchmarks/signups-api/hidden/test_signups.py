"""Hidden acceptance tests for the signups-api benchmark (held out), written from brief.md's prose alone.

The brief names no route, field spelling or status code: `conftest.py` finds them, and a test holds the product only to
what the brief says. Each test uses workshops and names of its own.
"""

import httpx

from conftest import ok, refused, unique


def test_adds_a_workshop_with_its_name_and_places_and_lists_it_with_every_place_free(signups):
    name = unique("Raku firing")
    made = signups.add_workshop(name, places=6)
    listed = signups.listed_workshop(made)
    assert listed is not None and listed.get(signups.name_key) == name, "the workshop added is not listed"
    assert signups.free(made) == 6


def test_people_get_a_place_while_there_are_places(signups):
    workshop = signups.add_workshop(places=3)
    ann, bob = unique("Ann"), unique("Bob")
    assert ok(signups.sign_up(workshop, ann)) and ok(signups.sign_up(workshop, bob))
    placed, waiting = signups.view(workshop)
    assert set(placed) == {ann, bob} and waiting == []


def test_once_full_people_wait_in_the_order_they_came(signups):
    workshop = signups.add_workshop(places=2)
    people = [unique(n) for n in ("Ann", "Bob", "Cid", "Dee", "Eve")]
    for person in people:
        assert ok(signups.sign_up(workshop, person)), person
    placed, waiting = signups.view(workshop)
    assert set(placed) == set(people[:2]), placed
    assert waiting == people[2:], waiting


def test_a_place_given_up_goes_to_the_first_one_waiting(signups):
    workshop = signups.add_workshop(places=1)
    ann, bob, cid = unique("Ann"), unique("Bob"), unique("Cid")
    for person in (ann, bob, cid):
        assert ok(signups.sign_up(workshop, person))
    assert ok(signups.cancel(workshop, ann))
    placed, waiting = signups.view(workshop)
    assert placed == [bob] and waiting == [cid], (placed, waiting)


def test_leaving_the_waiting_list_keeps_the_others_in_order(signups):
    workshop = signups.add_workshop(places=1)
    people = [unique(n) for n in ("Ann", "Bob", "Cid", "Dee")]
    for person in people:
        assert ok(signups.sign_up(workshop, person))
    assert ok(signups.cancel(workshop, people[2]))
    placed, waiting = signups.view(workshop)
    assert placed == [people[0]] and waiting == [people[1], people[3]], (placed, waiting)


def test_free_places_follow_every_sign_up_and_cancellation(signups):
    workshop = signups.add_workshop(places=2)
    ann, bob, cid = unique("Ann"), unique("Bob"), unique("Cid")
    assert signups.free(workshop) == 2
    assert ok(signups.sign_up(workshop, ann)) and signups.free(workshop) == 1
    assert ok(signups.sign_up(workshop, bob)) and signups.free(workshop) == 0
    assert ok(signups.sign_up(workshop, cid)) and signups.free(workshop) == 0
    assert ok(signups.cancel(workshop, ann)) and signups.free(workshop) == 0
    assert ok(signups.cancel(workshop, bob)) and signups.free(workshop) == 1


def test_one_person_signs_up_once_for_a_workshop_but_may_join_another(signups):
    pottery, carving = signups.add_workshop(places=3), signups.add_workshop(places=3)
    ann = unique("Ann")
    assert ok(signups.sign_up(pottery, ann))
    assert refused(signups.sign_up(pottery, ann))
    placed, waiting = signups.view(pottery)
    assert placed + waiting == [ann], (placed, waiting)
    assert ok(signups.sign_up(carving, ann))
    assert signups.view(carving)[0] == [ann]


def test_refuses_what_makes_no_sense_and_saves_nothing(signups):
    workshop = signups.add_workshop(places=2)
    before = len(signups.workshops())
    for wrong in ({"places": 4}, {"name": "", "places": 4}, {"name": unique("Glaze"), "places": 0},
                  {"name": unique("Glaze"), "places": -3}, {"name": unique("Glaze"), "places": "lots"}):
        answer = signups.post_workshop(wrong)
        assert refused(answer), f"{wrong} answered {answer.status_code}"
    assert len(signups.workshops()) == before
    for wrong in ({}, {"name": ""}):
        answer = signups.post_sign_up(workshop, wrong)
        assert refused(answer), f"a sign-up {wrong} answered {answer.status_code}"
    assert signups.view(workshop) == ([], [])
    assert signups.free(workshop) == 2


def test_says_so_when_the_workshop_or_the_person_is_not_there(signups):
    missing = signups.missing_workshop()
    assert refused(signups.sign_up(missing, unique("Ann")))
    assert all(refused(answer) for answer in signups.view_answers(missing))
    workshop = signups.add_workshop(places=2)
    ann = unique("Ann")
    assert ok(signups.sign_up(workshop, ann))
    assert refused(signups.cancel(workshop, unique("Nobody")))
    assert signups.view(workshop) == ([ann], [])


def test_workshops_places_and_the_waiting_order_survive_a_restart(service, signups):
    name = unique("Spoon carving")
    workshop = signups.add_workshop(name, places=1)
    people = [unique(n) for n in ("Ann", "Bob", "Cid")]
    for person in people:
        assert ok(signups.sign_up(workshop, person))
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        signups.client = fresh
        try:
            assert signups.listed_workshop(workshop) is not None
            assert signups.view(workshop) == ([people[0]], people[1:])
            assert signups.free(workshop) == 0
        finally:
            signups.client = httpx.Client(base_url=service.url, timeout=10, follow_redirects=True)
