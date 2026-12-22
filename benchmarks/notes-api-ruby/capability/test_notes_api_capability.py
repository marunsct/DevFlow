"""Capability tests for notes-api (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. Proven both ways by `scripts/bench/check_added_tests.py notes-api` (`capability-breaks.json`).
The notes-api siblings run this set unchanged, so nothing here depends on the language a product is written in.
"""

import uuid

import httpx


def _new(api, title=None, body="text"):
    title = title or f"note {uuid.uuid4().hex[:8]}"
    response = api.post("/notes", json={"title": title, "body": body})
    assert response.status_code == 201, response.text
    return response.json()


def _is_note(value):
    return (isinstance(value, dict) and type(value.get("id")) is int
            and isinstance(value.get("title"), str) and isinstance(value.get("body"), str))


def _same(one, other):
    return all(one.get(key) == other.get(key) for key in ("id", "title", "body"))


def _fresh(service):
    return httpx.Client(base_url=service.url, timeout=10)


def test_every_answer_holds_a_note_with_an_integer_id_and_text(api):
    """The hidden set checks the id's type on the create answer only; fetch, update and list answer notes too.

    Brief: "A note is `{"id": <integer>, "title": <string>, "body": <string>}`."
    """
    note = _new(api, "Shape", "of a note")
    assert _is_note(note)
    fetched = api.get(f"/notes/{note['id']}").json()
    assert _is_note(fetched) and _same(fetched, note)
    updated = api.put(f"/notes/{note['id']}", json={"title": "Shape 2", "body": "still a note"}).json()
    assert _is_note(updated)
    listed = api.get("/notes").json()
    assert isinstance(listed, list) and listed and all(_is_note(item) for item in listed)


def test_the_list_holds_every_note_past_a_hundred(api):
    """A list cut to a page (the first 50 or 100) passes a check on two notes.

    Brief: "`GET /notes` answers 200 with a JSON array of every note."
    """
    tag = uuid.uuid4().hex[:6]
    made = {_new(api, f"many {tag} {n}", str(n))["id"]: f"many {tag} {n}" for n in range(120)}
    listed = api.get("/notes")
    assert listed.status_code == 200
    titles = {item["id"]: item["title"] for item in listed.json()}
    assert {note_id: titles.get(note_id) for note_id in made} == made


def test_an_update_answers_the_note_with_its_id_and_both_new_values(api):
    """The hidden set reads only the title from the update's answer.

    Brief: "`PUT /notes/{id}` with `{"title": ..., "body": ...}` replaces both and answers 200 with the note"
    """
    note = _new(api, "Old title", "old body")
    answer = api.put(f"/notes/{note['id']}", json={"title": "New title", "body": "new body"})
    assert answer.status_code == 200
    assert _same(answer.json(), {"id": note["id"], "title": "New title", "body": "new body"})


def test_an_update_leaves_every_other_note_as_it_was(api):
    """An update that reaches past its own note (a missing condition) passes a check on the note updated.

    Brief: "`PUT /notes/{id}` with `{"title": ..., "body": ...}` replaces both"
    """
    target, other = _new(api, "Target", "before"), _new(api, "Bystander", "untouched")
    assert api.put(f"/notes/{target['id']}", json={"title": "Changed", "body": "after"}).status_code == 200
    assert _same(api.get(f"/notes/{other['id']}").json(), other)


def test_a_delete_leaves_every_other_note_in_place(api):
    """The hidden set checks that the deleted note is gone, not that the others stay.

    Brief: "`DELETE /notes/{id}` answers 204, or 404."
    """
    gone, kept = _new(api, "Gone", "x"), _new(api, "Kept", "y")
    assert api.delete(f"/notes/{gone['id']}").status_code == 204
    fetched = api.get(f"/notes/{kept['id']}")
    assert fetched.status_code == 200 and _same(fetched.json(), kept)
    assert kept["id"] in {item["id"] for item in api.get("/notes").json()}


def test_an_update_survives_a_restart(service, api):
    """The hidden set restarts after a create only; an update kept in memory alone is lost.

    Brief: "Notes survive a restart of the service"
    """
    note = _new(api, "Draft", "first words")
    assert api.put(f"/notes/{note['id']}", json={"title": "Final", "body": "last words"}).status_code == 200
    service.restart()
    with _fresh(service) as fresh:
        fetched = fresh.get(f"/notes/{note['id']}")
    assert fetched.status_code == 200
    assert _same(fetched.json(), {"id": note["id"], "title": "Final", "body": "last words"})


def test_a_delete_survives_a_restart(service, api):
    """A note deleted only in memory comes back after a restart.

    Brief: "Notes survive a restart of the service"
    """
    note = _new(api, "Delete me", "for good")
    assert api.delete(f"/notes/{note['id']}").status_code == 204
    service.restart()
    with _fresh(service) as fresh:
        assert fresh.get(f"/notes/{note['id']}").status_code == 404
        assert note["id"] not in {item["id"] for item in fresh.get("/notes").json()}


def test_a_note_made_after_a_restart_takes_no_id_already_in_use(service, api):
    """An id counter that starts again after a restart hands out an id a stored note already has.

    Brief: "Notes survive a restart of the service"
    """
    kept = _new(api, "Before the restart", "kept")
    before = {item["id"]: item for item in api.get("/notes").json()}
    service.restart()
    with _fresh(service) as fresh:
        made = fresh.post("/notes", json={"title": "After the restart", "body": "new"})
        assert made.status_code == 201
        assert made.json()["id"] not in before
        after = {item["id"]: item for item in fresh.get("/notes").json()}
        assert set(before) | {made.json()["id"]} == set(after)
        assert all(_same(after[note_id], note) for note_id, note in before.items())
        assert _same(fresh.get(f"/notes/{kept['id']}").json(), kept)


def test_a_fetched_note_has_its_text_exactly_as_written(api):
    """Text outside plain ASCII, quotes, backslashes, tabs and the spaces around a body come back unchanged.

    Brief: "`GET /notes/{id}` answers 200 with the note"
    """
    title = "Café ☕ “quoted” 日本語 \"plain\" back\\slash"
    body = "  indented line\n\ttabbed\nemoji 🎉 and ü\n  trailing spaces  \n"
    note = _new(api, title, body)
    fetched = api.get(f"/notes/{note['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == title and fetched.json()["body"] == body
