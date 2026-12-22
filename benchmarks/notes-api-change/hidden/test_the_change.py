"""Hidden tests for the change: tags, the tag filter and the search (brief.md's Interface)."""

import uuid


def _note(api, **extra):
    body = {"title": f"note {uuid.uuid4().hex[:6]}", "body": "text", **extra}
    made = api.post("/notes", json=body)
    assert made.status_code == 201, made.text
    return made.json()


def _ids(answer):
    assert answer.status_code == 200, answer.text
    return {note["id"] for note in answer.json()}


def test_a_new_note_has_no_tags_unless_given_some(api):
    assert _note(api)["tags"] == []
    tagged = _note(api, tags=["work", "urgent"])
    assert tagged["tags"] == ["work", "urgent"]
    assert api.get(f"/notes/{tagged['id']}").json()["tags"] == ["work", "urgent"]


def test_an_update_replaces_the_tags_or_keeps_them_when_left_out(api):
    note = _note(api, tags=["draft"])
    replaced = api.put(f"/notes/{note['id']}", json={"title": "Second", "body": "b", "tags": ["final", "shared"]})
    assert replaced.status_code == 200 and replaced.json()["tags"] == ["final", "shared"]
    kept = api.put(f"/notes/{note['id']}", json={"title": "Third", "body": "c"})
    assert kept.status_code == 200 and kept.json()["tags"] == ["final", "shared"]
    stored = api.get(f"/notes/{note['id']}").json()
    assert stored["title"] == "Third" and stored["tags"] == ["final", "shared"]


def test_tags_that_are_not_non_empty_strings_are_refused_and_nothing_changes(api):
    before = len(api.get("/notes").json())
    for bad in ("work", [""], [1], [None], {"a": "b"}):
        assert api.post("/notes", json={"title": "t", "body": "b", "tags": bad}).status_code in (400, 422), bad
    assert len(api.get("/notes").json()) == before
    note = _note(api, tags=["keep"])
    refused = api.put(f"/notes/{note['id']}", json={"title": "New", "body": "n", "tags": ["ok", ""]})
    assert refused.status_code in (400, 422)
    assert api.get(f"/notes/{note['id']}").json() == note


def test_the_tag_filter_lists_only_the_notes_with_that_tag(api):
    tag = f"t{uuid.uuid4().hex[:6]}"
    exact = _note(api, tags=["other", tag])
    longer = _note(api, tags=[tag + "x"])
    untagged = _note(api)
    found = api.get("/notes", params={"tag": tag})
    assert _ids(found) & {exact["id"], longer["id"], untagged["id"]} == {exact["id"]}
    assert all(tag in note["tags"] for note in found.json())


def test_the_search_finds_text_in_a_title_or_a_body_without_regard_to_capitals(api):
    word = f"w{uuid.uuid4().hex[:6]}"
    in_title = _note(api, title=f"About {word.upper()} today")
    in_body = _note(api, body=f"the {word} is here")
    neither = _note(api, title="Nothing", body="to see")
    found = api.get("/notes", params={"q": word[:3] + word[3:].upper()})
    assert _ids(found) & {in_title["id"], in_body["id"], neither["id"]} == {in_title["id"], in_body["id"]}
    assert all(word in (note["title"] + note["body"]).lower() for note in found.json())
