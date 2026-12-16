"""Quality tests for the roombook-api benchmark (held out, first contact): the brief's stated rules at their edges.

Each holds the product to a sentence of the brief; none asks for anything the brief does not say.
"""

import uuid


def _room(api):
    answer = api.post("/rooms", json={"name": f"Room {uuid.uuid4().hex[:6]}"})
    assert answer.status_code == 201, answer.text
    return answer.json()


def _book(api, room, start, end, day="2026-12-01", end_day=None):
    return api.post("/bookings", json={"room": room["id"], "title": "Review", "start": f"{day}T{start}",
                                       "end": f"{end_day or day}T{end}"})


def _listed(api, room, day=None):
    answer = api.get(f"/rooms/{room['id']}/bookings", params={"date": day} if day else None)
    assert answer.status_code == 200, answer.text
    return [(b["start"], b["end"]) for b in answer.json()]


def test_a_booking_inside_or_around_another_is_refused(api):
    """'A booking that overlaps another booking of the same room in any way, even one lying wholly inside it or around
    it, is refused with 409.'"""
    room = _room(api)
    assert _book(api, room, "10:00", "11:00").status_code == 201
    assert _book(api, room, "10:15", "10:45").status_code == 409
    assert _book(api, room, "09:00", "12:00").status_code == 409
    assert _book(api, room, "10:00", "11:00").status_code == 409


def test_the_day_s_list_leaves_out_other_days(api):
    """'`GET /rooms/{id}/bookings?date=2026-12-01` lists that room's bookings on that day only, earliest first'"""
    room = _room(api)
    for day in ("2026-11-30", "2026-12-01", "2026-12-02"):
        assert _book(api, room, "09:00", "10:00", day=day).status_code == 201
    assert _listed(api, room, "2026-12-01") == [("2026-12-01T09:00", "2026-12-01T10:00")]
    assert _listed(api, room, "2026-12-05") == []
    assert [start for start, _ in _listed(api, room)] == ["2026-11-30T09:00", "2026-12-01T09:00", "2026-12-02T09:00"]


def test_a_booking_crossing_midnight_is_refused(api):
    """'A booking must end after it starts and on the same day it starts; one crossing midnight is refused ... with
    400.'"""
    room = _room(api)
    assert _book(api, room, "23:00", "01:00", day="2026-12-01", end_day="2026-12-02").status_code == 400
    assert _listed(api, room) == []


def test_a_refused_booking_saves_nothing(api):
    """'Anything refused is not saved.'"""
    room = _room(api)
    assert _book(api, room, "09:00", "10:00").status_code == 201
    assert _book(api, room, "09:30", "10:30").status_code == 409
    assert _book(api, room, "12:00", "11:00").status_code == 400
    assert _listed(api, room) == [("2026-12-01T09:00", "2026-12-01T10:00")]


def test_cancelling_a_booking_that_does_not_exist_answers_404(api):
    """'`DELETE /bookings/{id}` cancels a booking and answers 204, or 404 when there is no such booking'"""
    assert api.delete("/bookings/987654321").status_code == 404
