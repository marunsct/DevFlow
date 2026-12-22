"""Capability tests for roombook-api (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. Overlaps are decided here from the times written (an independent oracle). The tests share one service,
so each books rooms of its own. Proven both ways by `scripts/bench/check_added_tests.py roombook-api`
(`capability-breaks.json`).
"""

import random
import uuid

import httpx

_GRID = ("08:30", "09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "12:30")
_HELD = (("09:00", "10:00"), ("10:30", "11:00"), ("11:30", "12:00"))


def _room(api):
    answer = api.post("/rooms", json={"name": f"Room {uuid.uuid4().hex[:6]}"})
    assert answer.status_code == 201, answer.text
    return answer.json()


def _post(api, room, start, end, title="Stand-up"):
    return api.post("/bookings", json={"room": room["id"], "title": title, "start": start, "end": end})


def _book(api, room, start, end, day="2026-12-01"):
    return _post(api, room, f"{day}T{start}", f"{day}T{end}")


def _listed(api, room, day=None):
    answer = api.get(f"/rooms/{room['id']}/bookings", params={"date": day} if day else None)
    assert answer.status_code == 200, answer.text
    return [(b["start"], b["end"]) for b in answer.json()]


def test_every_interval_is_refused_exactly_when_it_overlaps_one_of_several_bookings(api):
    """Every half-hour interval from 08:30 to 12:30 against a room already holding three bookings.

    Brief: "A booking that overlaps another booking of the same room in any way, even one lying wholly inside it or
    around it, is refused with 409."
    """
    wrong = []
    for first in range(len(_GRID)):
        for last in range(first + 1, len(_GRID)):
            start, end = _GRID[first], _GRID[last]
            room = _room(api)
            for held_start, held_end in _HELD:
                assert _book(api, room, held_start, held_end).status_code == 201
            clashes = any(start < held_end and held_start < end for held_start, held_end in _HELD)
            status = _book(api, room, start, end).status_code
            if status != (409 if clashes else 201):
                wrong.append((start, end, status))
    assert wrong == []


def test_all_of_a_room_s_bookings_are_listed_earliest_first_whatever_order_they_were_made(api):
    """The quality set makes its days in order; here they are made shuffled, over days and within a day.

    Brief: "without `date` it lists all of the room's bookings, earliest first"
    """
    room = _room(api)
    wanted = [(f"2026-{month}-{day}T{start}", f"2026-{month}-{day}T{end}")
              for month, day in (("11", "28"), ("12", "01"), ("12", "09"), ("12", "10"))
              for start, end in (("08:00", "08:30"), ("10:00", "11:00"), ("13:15", "14:00"), ("17:00", "18:30"))]
    order = list(wanted)
    random.Random(1201).shuffle(order)
    for start, end in order:
        assert _post(api, room, start, end).status_code == 201
    assert _listed(api, room) == wanted


def test_a_booking_ending_on_another_day_is_refused_whatever_its_hours(api):
    """The quality set crosses midnight with an end hour before the start hour; here the hours alone look right.

    Brief: "A booking must end after it starts and on the same day it starts"
    """
    room = _room(api)
    for start, end in (("2026-12-01T09:00", "2026-12-02T10:00"), ("2026-12-02T09:00", "2026-12-01T10:00"),
                       ("2026-12-01T08:00", "2026-12-08T17:00"), ("2026-12-31T09:00", "2027-01-01T09:30")):
        answer = _post(api, room, start, end)
        assert answer.status_code == 400, (start, end, answer.status_code, answer.text[:300])
    assert _listed(api, room) == []


def test_a_cancelled_booking_cannot_be_cancelled_again(api):
    """Once cancelled there is no such booking, so a second cancel finds nothing.

    Brief: "`DELETE /bookings/{id}` cancels a booking and answers 204, or 404 when there is no such booking"
    """
    room = _room(api)
    booking = _book(api, room, "15:00", "16:00").json()
    assert api.delete(f"/bookings/{booking['id']}").status_code == 204
    assert api.delete(f"/bookings/{booking['id']}").status_code == 404


def test_a_cancellation_is_kept_across_a_restart(service, api):
    """The hidden restart test keeps a booking; a cancelled one must stay cancelled and its time free.

    Brief: "Nothing may be lost when it restarts."
    """
    room = _room(api)
    kept = _book(api, room, "09:00", "10:00", day="2026-12-04").json()
    gone = _book(api, room, "11:00", "12:00", day="2026-12-04").json()
    assert api.delete(f"/bookings/{gone['id']}").status_code == 204
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert _listed(fresh, room) == [(kept["start"], kept["end"])]
        assert _book(fresh, room, "11:00", "12:00", day="2026-12-04").status_code == 201


def test_rooms_made_after_a_restart_do_not_take_the_place_of_old_ones(service, api):
    """A counter of ids kept only in memory starts again after a restart and hands out ids already in use.

    Brief: "Nothing may be lost when it restarts."
    """
    old_room = _room(api)
    old_booking = _book(api, old_room, "09:00", "10:00", day="2026-12-05").json()
    rooms_before = {str(r["id"]): r["name"] for r in api.get("/rooms").json()}
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        new_rooms = [_room(fresh) for _ in range(3)]
        rooms_after = {str(r["id"]): r["name"] for r in fresh.get("/rooms").json()}
        assert len(rooms_after) == len(rooms_before) + 3, (rooms_before, new_rooms)
        assert {key: rooms_after.get(key) for key in rooms_before} == rooms_before
        assert _book(fresh, new_rooms[0], "09:00", "10:00", day="2026-12-05").status_code == 201
        assert _listed(fresh, old_room) == [(old_booking["start"], old_booking["end"])]
