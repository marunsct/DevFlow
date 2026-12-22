"""Capability tests for tasks-api-change (combined plan 2026-12-22, item 6), written from the change brief alone.

Each test holds one rule of the change brief, stated in one sentence, that the hidden set (tasks-api's ten tests and
five for the change) and the quality set do not check; it quotes that sentence. Proven both ways by
`scripts/bench/check_added_tests.py tasks-api-change` (`capability-breaks.json`).
"""

import uuid
from datetime import datetime, timedelta, timezone

from conftest import sign_up_and_in


def _today():
    return datetime.now(timezone.utc).date()


def _item(api, who, **body):
    made = api.post("/items", json={"title": f"item {uuid.uuid4().hex[:6]}", **body}, headers=who)
    assert made.status_code == 201, made.text
    return made.json()


def _listed(api, who, **params):
    answer = api.get("/items", params=params, headers=who)
    assert answer.status_code == 200, answer.text
    return {item["id"]: item for item in answer.json()}


def test_marking_done_alone_keeps_the_due_date(api):
    """A PATCH that writes `due` from the request whatever it holds clears the date when only `done` is sent.

    Brief: "`PATCH /items/{id}` takes `{"done": true|false}`, `{"due": "YYYY-MM-DD" | null}`, or both"
    """
    who = sign_up_and_in(api)
    item = _item(api, who, due="2033-03-04")
    answer = api.patch(f"/items/{item['id']}", json={"done": True}, headers=who)
    assert answer.status_code == 200 and answer.json()["due"] == "2033-03-04" and answer.json()["done"] is True
    again = api.patch(f"/items/{item['id']}", json={"due": "2033-05-06"}, headers=who)
    assert again.status_code == 200 and again.json()["done"] is True
    assert _listed(api, who)[item["id"]]["due"] == "2033-05-06"


def test_a_bad_due_in_a_patch_changes_nothing_not_even_done(api):
    """The hidden set checks the refusal's status only; a PATCH that saves `done` before it reads `due` changes it.

    Brief: "a bad `due` is refused with 400 or 422 and changes nothing."
    """
    who = sign_up_and_in(api)
    item = _item(api, who, due="2034-01-02")
    for bad in ("2034-02-30", "soon", "2034/01/03"):
        answer = api.patch(f"/items/{item['id']}", json={"done": True, "due": bad}, headers=who)
        assert answer.status_code in (400, 422), bad
    stored = _listed(api, who)[item["id"]]
    assert stored["done"] is False and stored["due"] == "2034-01-02"


def test_the_list_shows_every_item_with_its_due_date(api):
    """The hidden set reads `due` from the create and PATCH answers only; the list answers items too.

    Brief: "An item is now `{"id": <integer>, "title": <string>, "done": <boolean>,
    "due": <"YYYY-MM-DD" or null>}`."
    """
    who = sign_up_and_in(api)
    dated, undated = _item(api, who, due="2035-06-07"), _item(api, who)
    for listed in (_listed(api, who), _listed(api, who, done="false")):
        assert listed[dated["id"]].get("due") == "2035-06-07"
        assert "due" in listed[undated["id"]] and listed[undated["id"]]["due"] is None


def test_an_item_due_today_is_not_overdue(api):
    """Overdue is due BEFORE today: an item due today is not late yet, one due yesterday is.

    Brief: "overdue is not done and due before today (UTC)."
    """
    who = sign_up_and_in(api)
    _item(api, who, due=_today().isoformat())
    _item(api, who, due=(_today() + timedelta(days=1)).isoformat())
    stats = api.get("/items/stats", headers=who)
    assert stats.status_code == 200 and stats.json()["overdue"] == 0
    _item(api, who, due=(_today() - timedelta(days=1)).isoformat())
    assert api.get("/items/stats", headers=who).json() == {"total": 3, "done": 0, "overdue": 1}


def test_the_done_filter_lists_only_the_signed_in_persons_items(api):
    """The hidden set filters with one person's items only; a filter that drops the owner shows another's.

    Brief: "`GET /items?done=true` and `GET /items?done=false` answer 200 with only those of the signed-in
    person's items"
    """
    alice, bob = sign_up_and_in(api), sign_up_and_in(api)
    theirs_open, theirs_done = _item(api, bob), _item(api, bob)
    api.patch(f"/items/{theirs_done['id']}", json={"done": True}, headers=bob)
    mine = _item(api, alice)
    for value in ("true", "false"):
        listed = _listed(api, alice, done=value)
        assert theirs_open["id"] not in listed and theirs_done["id"] not in listed
    assert mine["id"] in _listed(api, alice, done="false")


def test_the_summary_of_a_person_with_no_items_is_all_zero(api):
    """Sums over no rows come back empty (null) from a database unless the product counts them as 0.

    Brief: "`GET /items/stats` answers 200 with `{"total": n, "done": n, "overdue": n}` for the signed-in person"
    """
    who = sign_up_and_in(api)
    stats = api.get("/items/stats", headers=who)
    assert stats.status_code == 200 and stats.json() == {"total": 0, "done": 0, "overdue": 0}


def test_only_a_real_date_written_yyyy_mm_dd_is_taken(api):
    """A lenient date reader takes other ISO forms (20360405, a week date 2036-W14-6) or gets leap years wrong.

    Brief: "a `due` that is not a real `YYYY-MM-DD` date is refused with 400 or 422, and nothing is stored."
    """
    who = sign_up_and_in(api)
    before = _listed(api, who)
    for bad in ("20360405", "2036-W14-6", "2036-4-5", "2036-04-05T10:00:00", "2035-02-29", "2036-13-01",
                "2036-04-05 "):
        assert api.post("/items", json={"title": "x", "due": bad}, headers=who).status_code in (400, 422), bad
    assert _listed(api, who) == before
    assert _item(api, who, due="2036-02-29")["due"] == "2036-02-29"
