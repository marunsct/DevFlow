"""Hidden tests for the change: room capacity, people per booking and moving a booking (brief.md's Interface)."""

import uuid

import httpx


def _room(api, **extra):
    answer = api.post("/rooms", json={"name": f"Room {uuid.uuid4().hex[:6]}", **extra})
    assert answer.status_code == 201, answer.text
    return answer.json()


def _book(api, room, start, end, day="2026-12-01", **extra):
    return api.post("/bookings", json={"room": room["id"], "title": "Team sync", "start": f"{day}T{start}",
                                       "end": f"{day}T{end}", **extra})


def _listed(api, room):
    answer = api.get(f"/rooms/{room['id']}/bookings")
    assert answer.status_code == 200, answer.text
    return [(b["title"], b["start"], b["end"]) for b in answer.json()]


def test_a_room_may_have_a_capacity_and_one_without_has_none(api):
    sized, plain = _room(api, capacity=6), _room(api)
    assert sized["capacity"] == 6 and plain["capacity"] is None, (sized, plain)
    listed = {str(r["id"]): r for r in api.get("/rooms").json()}
    assert listed[str(sized["id"])]["capacity"] == 6 and listed[str(plain["id"])]["capacity"] is None


def test_a_capacity_that_is_not_a_whole_number_of_one_or_more_is_refused_and_nothing_saved(api):
    before = len(api.get("/rooms").json())
    for capacity in (0, -3, 2.5, "six"):
        answer = api.post("/rooms", json={"name": f"Bad {uuid.uuid4().hex[:6]}", "capacity": capacity})
        assert answer.status_code == 400, (capacity, answer.status_code, answer.text[:300])
    assert len(api.get("/rooms").json()) == before


def test_a_booking_for_more_people_than_the_room_holds_is_refused_and_nothing_saved(api):
    small, open_room = _room(api, capacity=4), _room(api)
    for people in (5, 0, "four"):
        assert _book(api, small, "09:00", "10:00", people=people).status_code == 400, people
    assert _listed(api, small) == []
    fits = _book(api, small, "09:00", "10:00", people=4)
    assert fits.status_code == 201 and fits.json()["people"] == 4, fits.text
    assert _book(api, open_room, "09:00", "10:00", people=50).status_code == 201
    unsaid = _book(api, small, "11:00", "12:00")
    assert unsaid.status_code == 201 and unsaid.json()["people"] is None, unsaid.text


def test_a_booking_can_be_moved_and_its_old_time_booked_again(api):
    room = _room(api)
    booking = _book(api, room, "09:00", "10:00").json()
    moved = api.patch(f"/bookings/{booking['id']}", json={"start": "2026-12-01T14:00", "end": "2026-12-01T15:30",
                                                          "title": "Moved sync"})
    assert moved.status_code == 200, moved.text
    body = moved.json()
    assert (str(body["id"]), body["title"], body["start"], body["end"]) == (
        str(booking["id"]), "Moved sync", "2026-12-01T14:00", "2026-12-01T15:30"), body
    assert _listed(api, room) == [("Moved sync", "2026-12-01T14:00", "2026-12-01T15:30")]
    assert _book(api, room, "09:00", "10:00").status_code == 201
    shifted = api.patch(f"/bookings/{booking['id']}", json={"end": "2026-12-01T16:00"})
    assert shifted.status_code == 200 and shifted.json()["start"] == "2026-12-01T14:00", shifted.text
    later = api.patch(f"/bookings/{booking['id']}", json={"start": "2026-12-01T14:30", "end": "2026-12-01T16:30"})
    assert later.status_code == 200, later.text


def test_a_move_onto_another_booking_or_to_bad_times_is_refused_and_changes_nothing(api):
    room = _room(api)
    first = _book(api, room, "09:00", "10:00").json()
    _book(api, room, "11:00", "12:00")
    assert api.patch(f"/bookings/{first['id']}", json={"start": "2026-12-01T10:30",
                                                       "end": "2026-12-01T11:30"}).status_code == 409
    assert api.patch(f"/bookings/{first['id']}", json={"end": "2026-12-01T08:00"}).status_code == 400
    assert api.patch(f"/bookings/{first['id']}", json={"start": "2026-12-01T23:00",
                                                       "end": "2026-12-02T01:00"}).status_code == 400
    assert _listed(api, room) == [("Team sync", "2026-12-01T09:00", "2026-12-01T10:00"),
                                  ("Team sync", "2026-12-01T11:00", "2026-12-01T12:00")]
    known = first["id"]
    missing = 987654321 if isinstance(known, int) and not isinstance(known, bool) else "987654321"
    assert api.patch(f"/bookings/{missing}", json={"title": "Ghost"}).status_code == 404


def test_capacities_people_and_moves_survive_a_restart(service, api):
    room = _room(api, capacity=3)
    booking = _book(api, room, "09:00", "10:00", day="2026-12-06", people=2).json()
    assert api.patch(f"/bookings/{booking['id']}", json={"start": "2026-12-06T13:00",
                                                         "end": "2026-12-06T14:00"}).status_code == 200
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        listed = {str(r["id"]): r for r in fresh.get("/rooms").json()}
        assert listed[str(room["id"])]["capacity"] == 3
        rows = fresh.get(f"/rooms/{room['id']}/bookings").json()
        assert [(b["start"], b["people"]) for b in rows] == [("2026-12-06T13:00", 2)], rows
        assert _book(fresh, room, "15:00", "16:00", day="2026-12-06", people=4).status_code == 400
