"""Capability tests for polls-api (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The shares are computed here with exact fractions (an independent oracle); half-way cases are left
out, as the brief does not say which way they go. Each test makes polls of its own, so they share one service.
Proven both ways by `scripts/bench/check_added_tests.py polls-api` (`capability-breaks.json`).
"""

import uuid
from fractions import Fraction

import httpx


def _poll(api, options=("Saturday", "Sunday")):
    answer = api.post("/polls", json={"question": f"Which? {uuid.uuid4().hex[:6]}", "options": list(options)})
    assert answer.status_code == 201, answer.text
    return answer.json()


def _vote(api, poll, voter, option):
    return api.post(f"/polls/{poll['id']}/votes", json={"voter": voter, "option": option})


def _results(api, poll):
    answer = api.get(f"/polls/{poll['id']}/results")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _share(votes: int, total: int) -> float | None:
    """The share rounded to one decimal place; None on a half-way case."""
    tenths = Fraction(votes * 1000, total)
    if tenths.denominator == 2:
        return None
    return int(tenths + Fraction(1, 2)) / 10


def test_every_share_is_its_exact_percent_rounded_to_one_decimal(api):
    """Polls of three to seven options with uneven counts: each percent against the exact share, rounded.

    Brief: "`percent` each option's share of all votes rounded to one decimal place"
    """
    wrong = []
    for counts in ((1, 1, 1), (1, 2, 4), (3, 3, 1), (1, 1, 1, 1, 1, 1, 1), (2, 5, 4), (1, 0, 5, 0, 7),
                   (6, 1, 0, 2), (4, 4, 4, 1, 0, 0)):
        options = [f"opt{n}" for n in range(len(counts))]
        poll = _poll(api, options)
        voter = 0
        for option, count in zip(options, counts):
            for _ in range(count):
                voter += 1
                assert _vote(api, poll, f"person{voter}", option).status_code == 201
        results = _results(api, poll)
        total = sum(counts)
        for option, count, row in zip(options, counts, results["results"]):
            want = _share(count, total)
            if row["option"] != option or row["votes"] != count or (
                    want is not None and not (isinstance(row["percent"], (int, float))
                                              and abs(row["percent"] - want) < 1e-9)):
                wrong.append((counts, option, row, want))
        if results["total"] != total:
            wrong.append((counts, "total", results["total"]))
    assert wrong == []


def test_a_poll_missing_its_question_or_its_list_of_options_is_refused_and_nothing_saved(api):
    """The hidden set sends both fields every time; here one is missing, null, or the options are not a list.

    Brief: "A poll needs a question and at least two options, no two of them the same; otherwise answer 400 and save
    nothing."
    """
    before = len(api.get("/polls").json())
    for body in ({"options": ["Yes", "No"]}, {"question": "Which colour?"}, {"question": None, "options": ["A", "B"]},
                 {"question": "Which colour?", "options": None}, {"question": "Which colour?", "options": "AB"},
                 {"question": "Which colour?", "options": "Red, Green"}):
        answer = api.post("/polls", json=body)
        assert answer.status_code == 400, (body, answer.status_code, answer.text[:300])
    assert len(api.get("/polls").json()) == before


def test_a_closed_poll_is_still_closed_after_a_restart(service, api):
    """The hidden restart test keeps an open poll; a poll closed before a restart must not open again.

    Brief: "Nothing may be lost when it restarts."
    """
    poll = _poll(api, ("North", "South"))
    assert _vote(api, poll, "Kai", "North").status_code == 201
    assert api.post(f"/polls/{poll['id']}/close").status_code == 200
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert fresh.get(f"/polls/{poll['id']}").json()["open"] is False
        assert _vote(fresh, poll, "Lea", "South").status_code == 409
        assert _results(fresh, poll)["total"] == 1


def test_a_poll_made_after_a_restart_does_not_take_the_place_of_an_old_one(service, api):
    """A counter of ids kept only in memory starts again after a restart and hands out an id already in use.

    Brief: "Nothing may be lost when it restarts."
    """
    for _ in range(3):
        _poll(api, ("Tea", "Coffee"))
    before = {str(p["id"]): p["question"] for p in api.get("/polls").json()}
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        new = [_poll(fresh, ("Cake", "Pie")) for _ in range(3)]
        assert not {str(p["id"]) for p in new} & set(before), new
        after = {str(p["id"]): p["question"] for p in fresh.get("/polls").json()}
        assert len(after) == len(before) + 3
        assert {key: after.get(key) for key in before} == before


def test_the_list_holds_every_poll_however_many_there_are(api):
    """The hidden set makes two polls; a list cut to a page or a default limit loses the rest.

    Brief: "`GET /polls` lists every poll"
    """
    made = [_poll(api, ("Yes", "No")) for _ in range(120)]
    listed = api.get("/polls")
    assert listed.status_code == 200
    ids = [str(p["id"]) for p in listed.json()]
    assert {str(p["id"]) for p in made} <= set(ids), len(ids)
    assert len(ids) == len(set(ids))


def test_closing_answers_with_the_whole_poll(api):
    """The hidden set reads only `open` from the close answer; it is the poll, with its id, question and options.

    Brief: "`POST /polls/{id}/close` closes a poll and answers 200 with the poll, now `"open": false`"
    """
    poll = _poll(api, ("Oak", "Elm", "Ash"))
    closed = api.post(f"/polls/{poll['id']}/close")
    assert closed.status_code == 200, closed.text
    body = closed.json()
    assert (str(body["id"]), body["question"], body["options"], body["open"]) == (
        str(poll["id"]), poll["question"], ["Oak", "Elm", "Ash"], False), body
    listed = {str(p["id"]): p for p in api.get("/polls").json()}
    assert listed[str(poll["id"])]["open"] is False
