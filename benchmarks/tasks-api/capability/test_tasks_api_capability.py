"""Capability tests for tasks-api (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. Proven both ways by `scripts/bench/check_added_tests.py tasks-api` (`capability-breaks.json`).
"""

import uuid

from conftest import sign_up_and_in


def _name():
    return f"user{uuid.uuid4().hex[:8]}"


def _item(api, who, title=None):
    made = api.post("/items", json={"title": title or f"item {uuid.uuid4().hex[:6]}"}, headers=who)
    assert made.status_code == 201, made.text
    return made.json()


def _listed(api, who):
    answer = api.get("/items", headers=who)
    assert answer.status_code == 200, answer.text
    return {item["id"]: item for item in answer.json()}


def _sign_in(api, username, password):
    signed = api.post("/signin", json={"username": username, "password": password})
    assert signed.status_code == 200, signed.text
    return {"Authorization": f"Bearer {signed.json()['token']}"}


def test_a_missing_or_empty_password_is_refused(api):
    """The hidden and quality sets refuse a bad username only.

    Brief: "A missing or empty username or password is refused with 400 or 422."
    """
    for body in ({"username": _name(), "password": ""}, {"username": _name()}):
        assert api.post("/signup", json=body).status_code in (400, 422), body


def test_a_refused_sign_up_stores_no_account(api):
    """An account saved before its password is checked takes the name: the right sign-up after it then meets 409.

    Brief: "Invalid input is refused without storing anything"
    """
    name = _name()
    assert api.post("/signup", json={"username": name, "password": ""}).status_code in (400, 422)
    assert api.post("/signup", json={"username": name, "password": "a-real-pass-1"}).status_code == 201


def test_signing_in_as_nobody_is_401(api):
    """The hidden set signs in with a wrong password only; a name with no account must answer the same 401.

    Brief: "or 401 when they do not match an account."
    """
    answer = api.post("/signin", json={"username": _name(), "password": "any-pass-123"})
    assert answer.status_code == 401


def test_marking_or_deleting_without_a_valid_token_is_401_and_changes_nothing(api):
    """The hidden set sends no token to the list and the create only.

    Brief: "Every request below sends the header `Authorization: Bearer <token>`; without a valid token it answers 401."
    """
    who = sign_up_and_in(api)
    item = _item(api, who, "guarded")
    for headers in ({}, {"Authorization": "Bearer not-a-token"}):
        assert api.patch(f"/items/{item['id']}", json={"done": True}, headers=headers).status_code == 401
        assert api.delete(f"/items/{item['id']}", headers=headers).status_code == 401
    stored = _listed(api, who)
    assert item["id"] in stored and stored[item["id"]]["done"] is False


def test_a_new_item_starts_not_done_even_when_sent_done(api):
    """A create that copies `done` from the request lets a client make an item that starts done.

    Brief: "Create an item with a title; it starts not done"
    """
    who = sign_up_and_in(api)
    before = _listed(api, who)
    made = api.post("/items", json={"title": "sent done", "done": True}, headers=who)
    if made.status_code in (400, 422):
        assert _listed(api, who) == before
        return
    assert made.status_code == 201 and made.json()["done"] is False
    assert _listed(api, who)[made.json()["id"]]["done"] is False


def test_marking_an_item_answers_the_whole_item(api):
    """The hidden set reads only `done` from the answer.

    Brief: "`PATCH /items/{id}` with `{"done": true|false}` answers 200 with the item"
    """
    who = sign_up_and_in(api)
    item = _item(api, who, "Water the plants")
    answer = api.patch(f"/items/{item['id']}", json={"done": True}, headers=who)
    assert answer.status_code == 200
    marked = answer.json()
    assert type(marked.get("id")) is int and marked["id"] == item["id"]
    assert marked.get("title") == "Water the plants" and marked.get("done") is True


def test_a_mark_and_a_delete_survive_a_restart(api, service):
    """The hidden set restarts after a create only.

    Brief: "Accounts and items persist across restarts"
    """
    name, password = _name(), "keep-me-456"
    who = sign_up_and_in(api, name, password)
    marked, deleted, untouched = _item(api, who, "marked"), _item(api, who, "deleted"), _item(api, who, "untouched")
    assert api.delete(f"/items/{deleted['id']}", headers=who).status_code == 204
    assert api.patch(f"/items/{marked['id']}", json={"done": True}, headers=who).status_code == 200
    service.restart()
    stored = _listed(api, _sign_in(api, name, password))
    assert deleted["id"] not in stored
    assert stored[marked["id"]]["done"] is True and stored[untouched["id"]]["done"] is False


def test_a_taken_username_keeps_its_first_password(api):
    """A sign-up that writes over the account and then answers 409 hands the account to whoever asked second.

    Brief: "or 409 when the username is taken."
    """
    name = _name()
    assert api.post("/signup", json={"username": name, "password": "first-pass-1"}).status_code == 201
    assert api.post("/signup", json={"username": name, "password": "second-pass-2"}).status_code == 409
    assert api.post("/signin", json={"username": name, "password": "first-pass-1"}).status_code == 200
    assert api.post("/signin", json={"username": name, "password": "second-pass-2"}).status_code == 401
