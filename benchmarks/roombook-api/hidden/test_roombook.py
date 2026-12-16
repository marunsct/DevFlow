"""Hidden acceptance tests for the roombook-api benchmark (held out, first contact), written from brief.md alone.

The brief names every route, field and status code. The tests share one service, so each books a room of its own.
"""

import uuid

import httpx


def _room(api):
    name = f"Room {uuid.uuid4().hex[:6]}"
    answer = api.post("/rooms", json={"name": name})
    assert answer.status_code == 201, answer.text
    return answer.json()


def _book(api, room, start, end, title="Team sync", day="2026-12-01"):
    return api.post("/bookings", json={"room": room["id"], "title": title, "start": f"{day}T{start}",
                                       "end": f"{day}T{end}"})


def _listed(api, room, day=None):
    answer = api.get(f"/rooms/{room['id']}/bookings", params={"date": day} if day else None)
    assert answer.status_code == 200, answer.text
    return [(b["start"], b["end"]) for b in answer.json()]


def test_adds_a_room_and_lists_it(api):
    room = _room(api)
    assert room["id"] not in (None, "") and room["name"].startswith("Room ")
    assert room["name"] in [r["name"] for r in api.get("/rooms").json()]


def test_books_a_room_and_writes_the_times_back_as_given(api):
    room = _room(api)
    answer = _book(api, room, "09:00", "10:00", title="Planning")
    assert answer.status_code == 201, answer.text
    booking = answer.json()
    assert booking["id"] not in (None, "") and str(booking["room"]) == str(room["id"])
    assert (booking["title"], booking["start"], booking["end"]) == ("Planning", "2026-12-01T09:00", "2026-12-01T10:00")


def test_a_booking_overlapping_another_of_the_same_room_is_refused(api):
    room = _room(api)
    assert _book(api, room, "09:00", "10:00").status_code == 201
    assert _book(api, room, "09:30", "10:30").status_code == 409
    assert _book(api, room, "08:30", "09:15").status_code == 409


def test_a_booking_may_start_exactly_when_the_previous_one_ends(api):
    room = _room(api)
    assert _book(api, room, "09:00", "10:00").status_code == 201
    assert _book(api, room, "10:00", "11:00").status_code == 201
    assert _book(api, room, "08:00", "09:00").status_code == 201


def test_bookings_of_different_rooms_never_clash(api):
    first, second = _room(api), _room(api)
    assert _book(api, first, "14:00", "15:00").status_code == 201
    assert _book(api, second, "14:00", "15:00").status_code == 201


def test_a_booking_must_end_after_it_starts(api):
    room = _room(api)
    assert _book(api, room, "11:00", "10:00").status_code == 400
    assert _book(api, room, "11:00", "11:00").status_code == 400
    assert _listed(api, room) == []


def test_a_room_that_does_not_exist_answers_404(api):
    # An id no room has, of the same type as the product's own ids (a number for number ids, else text), so the
    # answer is about a room that does not exist, never about an id of the wrong type.
    known = _room(api)["id"]
    missing = 987654321 if isinstance(known, int) and not isinstance(known, bool) else "987654321"
    answer = api.post("/bookings", json={"room": missing, "title": "Ghost", "start": "2026-12-01T09:00",
                                         "end": "2026-12-01T10:00"})
    assert answer.status_code == 404


def test_a_day_s_bookings_are_listed_earliest_first(api):
    room = _room(api)
    for start, end in (("15:00", "16:00"), ("09:00", "09:30"), ("11:00", "12:00")):
        assert _book(api, room, start, end).status_code == 201
    assert _listed(api, room, "2026-12-01") == [("2026-12-01T09:00", "2026-12-01T09:30"),
                                               ("2026-12-01T11:00", "2026-12-01T12:00"),
                                               ("2026-12-01T15:00", "2026-12-01T16:00")]


def test_a_cancelled_booking_frees_its_time(api):
    room = _room(api)
    booking = _book(api, room, "13:00", "14:00").json()
    assert api.delete(f"/bookings/{booking['id']}").status_code == 204
    assert _listed(api, room) == []
    assert _book(api, room, "13:00", "14:00").status_code == 201


def test_rooms_and_bookings_survive_a_restart(service, api):
    room = _room(api)
    assert _book(api, room, "09:00", "10:00", day="2026-12-03").status_code == 201
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert room["name"] in [r["name"] for r in fresh.get("/rooms").json()]
        assert _listed(fresh, room) == [("2026-12-03T09:00", "2026-12-03T10:00")]
        assert _book(fresh, room, "09:30", "10:30", day="2026-12-03").status_code == 409
