"""Capability tests for signups-api (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The routes are found by `conftest.py` as for the hidden tests, and each test uses workshops and names
of its own. Proven both ways by `scripts/bench/check_added_tests.py signups-api` (`capability-breaks.json`).
"""

import httpx

from conftest import ok, refused, unique


def test_each_place_given_up_goes_to_the_next_one_waiting_in_turn(signups):
    """The hidden set passes one place on once; here places are given up again and again, and by one waiting too.

    Brief: "When someone with a place cancels, the first person on the waiting list gets that place straight away."
    """
    workshop = signups.add_workshop(places=2)
    ann, bob, cid, dee, eve, fay = (unique(n) for n in ("Ann", "Bob", "Cid", "Dee", "Eve", "Fay"))
    for person in (ann, bob, cid, dee, eve, fay):
        assert ok(signups.sign_up(workshop, person)), person
    for leaving, now_placed, now_waiting, free in ((ann, {bob, cid}, [dee, eve, fay], 0),
                                                   (eve, {bob, cid}, [dee, fay], 0),
                                                   (cid, {bob, dee}, [fay], 0),
                                                   (bob, {dee, fay}, [], 0),
                                                   (dee, {fay}, [], 1)):
        assert ok(signups.cancel(workshop, leaving))
        placed, waiting = signups.view(workshop)
        assert set(placed) == now_placed and len(placed) == len(now_placed), (leaving, placed, waiting)
        assert waiting == now_waiting, (leaving, placed, waiting)
        assert signups.free(workshop) == free, leaving


def test_a_sign_up_already_cancelled_cannot_be_cancelled_again(signups):
    """A product that marks a sign-up cancelled and keeps it answers a second cancellation as if it were the first.

    Brief: "If someone asks about a workshop that doesn't exist, or cancels when they aren't signed up, say so."
    """
    workshop = signups.add_workshop(places=2)
    ann, bob = unique("Ann"), unique("Bob")
    assert ok(signups.sign_up(workshop, ann)) and ok(signups.sign_up(workshop, bob))
    assert ok(signups.cancel(workshop, ann))
    assert refused(signups.cancel(workshop, ann))
    assert signups.view(workshop) == ([bob], [])
    assert signups.free(workshop) == 1


def test_cancelling_for_one_workshop_leaves_the_same_persons_other_sign_up(signups):
    """The hidden set signs one person up for two workshops; here one of the two is cancelled.

    Brief: "The same person can't sign up twice for one workshop, but they can sign up for different ones."
    """
    pottery, carving = signups.add_workshop(places=1), signups.add_workshop(places=1)
    ann, bob = unique("Ann"), unique("Bob")
    assert ok(signups.sign_up(pottery, bob)) and ok(signups.sign_up(pottery, ann))
    assert ok(signups.sign_up(carving, ann))
    assert ok(signups.cancel(carving, ann))
    assert signups.view(carving) == ([], [])
    assert signups.view(pottery) == ([bob], [ann])
    assert refused(signups.cancel(carving, bob))
    assert signups.view(pottery) == ([bob], [ann])


def test_sign_ups_for_one_workshop_leave_every_other_workshops_free_places(signups):
    """The hidden set reads one workshop at a time; here the free places of a workshop beside it must not move.

    Brief: "see all the workshops with how many places are still free in each"
    """
    busy, quiet = signups.add_workshop(places=3), signups.add_workshop(places=5)
    for person in (unique("Ann"), unique("Bob")):
        assert ok(signups.sign_up(busy, person))
    assert signups.free(busy) == 1
    assert signups.free(quiet) == 5
    assert signups.view(quiet) == ([], [])


def test_a_workshop_with_its_places_missing_or_not_a_number_is_refused(signups):
    """The hidden set refuses 0, a negative and a word; here the places are left out, empty or a true/false.

    Brief: "Refuse anything that makes no sense, like a workshop with no name or with no places"
    """
    before = len(signups.workshops())
    for wrong in ({"name": unique("Glaze")}, {"name": unique("Glaze"), "places": None},
                  {"name": unique("Glaze"), "places": True}, {"name": unique("Glaze"), "places": [4]}):
        answer = signups.post_workshop(wrong)
        assert refused(answer), f"{wrong} answered {answer.status_code}"
    assert len(signups.workshops()) == before


def test_a_workshop_name_of_spaces_or_not_text_is_refused(signups):
    """The hidden set refuses a missing and an empty name; a name of spaces, or none at all, is no name either.

    Brief: "Refuse anything that makes no sense, like a workshop with no name"
    """
    before = len(signups.workshops())
    for wrong in ({"name": "   ", "places": 4}, {"name": None, "places": 4}, {"name": ["Glaze"], "places": 4}):
        answer = signups.post_workshop(wrong)
        assert refused(answer), f"{wrong} answered {answer.status_code}"
    assert len(signups.workshops()) == before


def test_a_sign_up_with_a_name_of_spaces_or_not_text_is_refused_and_saves_nothing(signups):
    """The hidden set refuses a sign-up with no name and an empty one; here the name is spaces, null or a list.

    Brief: "or a sign-up without a name, and save nothing then"
    """
    workshop = signups.add_workshop(places=2)
    for wrong in ({"name": "   "}, {"name": None}, {"name": ["Ann"]}):
        answer = signups.post_sign_up(workshop, wrong)
        assert refused(answer), f"a sign-up {wrong} answered {answer.status_code}"
    assert signups.view(workshop) == ([], [])
    assert signups.free(workshop) == 2


def _after_a_restart(service, signups, check):
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10, follow_redirects=True) as fresh:
        signups.client = fresh
        try:
            check()
        finally:
            signups.client = httpx.Client(base_url=service.url, timeout=10, follow_redirects=True)


def test_a_place_passed_on_by_a_cancellation_survives_a_restart(service, signups):
    """The hidden set restarts after sign-ups only; a product that saves only sign-ups loses this.

    Brief: "Nothing may be lost when the service restarts."
    """
    workshop = signups.add_workshop(places=1)
    ann, bob, cid = unique("Ann"), unique("Bob"), unique("Cid")
    for person in (ann, bob, cid):
        assert ok(signups.sign_up(workshop, person))
    assert ok(signups.cancel(workshop, ann))

    def check():
        assert signups.view(workshop) == ([bob], [cid])
        assert signups.free(workshop) == 0

    _after_a_restart(service, signups, check)


def test_after_a_restart_a_new_sign_up_joins_the_back_of_the_line(service, signups):
    """A product that numbers the line with a counter starting again at each start puts the newcomer first.

    Brief: "once it is full they go on a waiting list, first come, first served"
    """
    workshop = signups.add_workshop(places=1)
    ann, bob, cid, dee = (unique(n) for n in ("Ann", "Bob", "Cid", "Dee"))
    for person in (ann, bob, cid):
        assert ok(signups.sign_up(workshop, person))

    def check():
        assert ok(signups.sign_up(workshop, dee))
        assert signups.view(workshop) == ([ann], [bob, cid, dee])

    _after_a_restart(service, signups, check)


def test_a_workshop_added_after_a_restart_is_a_new_one(service, signups):
    """A product that numbers workshops with a counter starting again at each start gives the new one an old id.

    Brief: "Nothing may be lost when the service restarts."
    """
    old = signups.add_workshop(unique("Raku"), places=2)
    ann = unique("Ann")
    assert ok(signups.sign_up(old, ann))

    def check():
        new = signups.add_workshop(unique("Spoons"), places=3)
        assert signups.key_of(new) != signups.key_of(old)
        assert signups.view(old) == ([ann], []) and signups.free(old) == 1
        assert signups.view(new) == ([], []) and signups.free(new) == 3

    _after_a_restart(service, signups, check)
