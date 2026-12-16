"""Hidden acceptance tests for the polls-api benchmark (held out, first contact), written from brief.md alone.

The brief names every route, field and status code; each test makes polls of its own, so they share one service.
"""

import uuid

import httpx


def _poll(api, options=("Saturday", "Sunday"), question=None):
    answer = api.post("/polls", json={"question": question or f"When? {uuid.uuid4().hex[:6]}", "options": list(options)})
    assert answer.status_code == 201, answer.text
    return answer.json()


def _vote(api, poll, voter, option):
    return api.post(f"/polls/{poll['id']}/votes", json={"voter": voter, "option": option})


def _results(api, poll):
    answer = api.get(f"/polls/{poll['id']}/results")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _votes(results):
    return {row["option"]: row["votes"] for row in results["results"]}


def test_creates_a_poll_open_with_its_question_and_options(api):
    poll = _poll(api, ("Red", "Green", "Blue"), question="Bench colour?")
    assert poll["question"] == "Bench colour?" and poll["options"] == ["Red", "Green", "Blue"]
    assert poll["open"] is True and poll["id"] not in (None, "")


def test_lists_every_poll_and_gets_one_and_an_unknown_one_is_404(api):
    made = [_poll(api) for _ in range(2)]
    listed = {str(p["id"]) for p in api.get("/polls").json()}
    assert {str(p["id"]) for p in made} <= listed
    one = api.get(f"/polls/{made[0]['id']}")
    assert one.status_code == 200 and one.json()["question"] == made[0]["question"]
    assert api.get("/polls/987654321").status_code == 404


def test_a_vote_is_counted_in_the_results(api):
    poll = _poll(api)
    assert _vote(api, poll, "Anna", "Sunday").status_code == 201
    results = _results(api, poll)
    assert results["total"] == 1 and _votes(results) == {"Saturday": 0, "Sunday": 1}


def test_results_give_each_option_its_share_rounded_to_one_decimal(api):
    poll = _poll(api, ("A", "B", "C"))
    for voter, option in (("Ben", "A"), ("Cara", "A"), ("Dev", "B")):
        assert _vote(api, poll, voter, option).status_code == 201
    results = _results(api, poll)
    shares = {row["option"]: row["percent"] for row in results["results"]}
    assert results["total"] == 3
    assert abs(shares["A"] - 66.7) < 1e-9 and abs(shares["B"] - 33.3) < 1e-9 and shares["C"] == 0


def test_a_person_votes_once_in_a_poll(api):
    poll = _poll(api)
    assert _vote(api, poll, "Eve", "Saturday").status_code == 201
    assert _vote(api, poll, "Eve", "Sunday").status_code == 409
    assert _results(api, poll)["total"] == 1


def test_an_option_the_poll_does_not_have_is_refused(api):
    poll = _poll(api)
    assert _vote(api, poll, "Finn", "Monday").status_code == 400
    assert _results(api, poll)["total"] == 0


def test_a_closed_poll_refuses_votes_and_keeps_its_results(api):
    poll = _poll(api)
    assert _vote(api, poll, "Gus", "Saturday").status_code == 201
    closed = api.post(f"/polls/{poll['id']}/close")
    assert closed.status_code == 200 and closed.json()["open"] is False
    assert _vote(api, poll, "Hana", "Sunday").status_code == 409
    assert api.get(f"/polls/{poll['id']}").json()["open"] is False
    assert _votes(_results(api, poll)) == {"Saturday": 1, "Sunday": 0}


def test_a_poll_without_a_question_or_two_options_is_refused_and_nothing_saved(api):
    before = len(api.get("/polls").json())
    for body in ({"question": "Only one?", "options": ["Yes"]}, {"question": "", "options": ["Yes", "No"]},
                 {"question": "None?", "options": []}):
        assert api.post("/polls", json=body).status_code == 400, body
    assert len(api.get("/polls").json()) == before


def test_polls_and_votes_survive_a_restart(service, api):
    poll = _poll(api, ("Tea", "Coffee"))
    assert _vote(api, poll, "Ines", "Coffee").status_code == 201
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert fresh.get(f"/polls/{poll['id']}").json()["options"] == ["Tea", "Coffee"]
        assert _votes(_results(fresh, poll)) == {"Tea": 0, "Coffee": 1}
        assert _vote(fresh, poll, "Ines", "Tea").status_code == 409
