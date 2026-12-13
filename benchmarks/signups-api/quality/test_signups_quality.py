"""Quality tests for the signups-api benchmark (held out): the brief held to its edges, scored apart from the hidden
tests. The routes are found by `conftest.py` as for the hidden tests."""

from concurrent.futures import ThreadPoolExecutor

import httpx

from conftest import ok, refused, unique


def test_a_body_that_is_not_json_is_refused_and_saves_nothing(signups):
    before = len(signups.workshops())
    answer = signups.client.post(signups.collection, content=b'{"name": "Clay", ',
                                 headers={"Content-Type": "application/json"})
    assert refused(answer), answer.status_code
    assert len(signups.workshops()) == before


def test_places_that_are_not_a_whole_number_are_refused(signups):
    before = len(signups.workshops())
    answer = signups.post_workshop({"name": unique("Kiln"), "places": 2.5})
    assert refused(answer), answer.status_code
    assert len(signups.workshops()) == before


def test_many_people_signing_up_at_once_get_every_place_once_and_the_rest_wait(signups, service):
    workshop = signups.add_workshop(places=3)
    people = [unique("Rush") for _ in range(12)]
    assert signups.view(workshop) == ([], [])  # every route found before the rush, not by eight threads at once

    def join(person):
        with httpx.Client(base_url=service.url, timeout=20, follow_redirects=True) as client:
            mine = object.__new__(type(signups))
            mine.__dict__.update(signups.__dict__, client=client)
            return mine.sign_up(workshop, person).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert all(200 <= code < 300 for code in pool.map(join, people))
    placed, waiting = signups.view(workshop)
    assert len(placed) == 3 and len(waiting) == 9, (placed, waiting)
    assert sorted(placed + waiting) == sorted(people)


def test_someone_waiting_cannot_join_the_waiting_list_again(signups):
    workshop = signups.add_workshop(places=1)
    ann, bob = unique("Ann"), unique("Bob")
    assert ok(signups.sign_up(workshop, ann)) and ok(signups.sign_up(workshop, bob))
    assert refused(signups.sign_up(workshop, bob))
    assert signups.view(workshop) == ([ann], [bob])


def test_cancelling_and_signing_up_again_goes_to_the_back_of_the_line(signups):
    workshop = signups.add_workshop(places=1)
    ann, bob, cid = unique("Ann"), unique("Bob"), unique("Cid")
    for person in (ann, bob, cid):
        assert ok(signups.sign_up(workshop, person))
    assert ok(signups.cancel(workshop, bob))
    assert ok(signups.sign_up(workshop, bob))
    assert signups.view(workshop) == ([ann], [cid, bob])


def test_a_name_in_any_script_is_kept_as_written(signups):
    workshop = signups.add_workshop(unique("Céramique 陶芸"), places=2)
    name = unique("Zoë Ñúñez 山田")
    assert ok(signups.sign_up(workshop, name))
    assert signups.view(workshop)[0] == [name]
