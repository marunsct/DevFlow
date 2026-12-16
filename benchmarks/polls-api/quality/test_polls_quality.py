"""Quality tests for the polls-api benchmark (held out, first contact): the brief's stated rules at their edges.

Each holds the product to a sentence of the brief; none asks for anything the brief does not say.
"""

import uuid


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


def test_the_same_name_in_other_capitals_is_the_same_voter(api):
    """'"Anna" and "anna" are the same person: a second vote is refused with 409.'"""
    poll = _poll(api)
    assert _vote(api, poll, "Anna", "Saturday").status_code == 201
    assert _vote(api, poll, "anna", "Sunday").status_code == 409
    assert _vote(api, poll, "ANNA", "Sunday").status_code == 409
    assert _results(api, poll)["total"] == 1


def test_two_options_the_same_are_refused_and_nothing_saved(api):
    """'at least two options, no two of them the same; otherwise answer 400 and save nothing.'"""
    before = len(api.get("/polls").json())
    answer = api.post("/polls", json={"question": "Twice?", "options": ["Yes", "No", "Yes"]})
    assert answer.status_code == 400
    assert len(api.get("/polls").json()) == before


def test_a_voter_name_of_only_spaces_or_none_is_refused(api):
    """'a vote without a voter's name (a name of only spaces is no name), is refused with 400.'"""
    poll = _poll(api)
    for body in ({"voter": "   ", "option": "Saturday"}, {"voter": "", "option": "Saturday"}, {"option": "Saturday"}):
        assert api.post(f"/polls/{poll['id']}/votes", json=body).status_code == 400, body
    assert _results(api, poll)["total"] == 0


def test_results_of_a_poll_nobody_voted_in_are_zero(api):
    """'(0 for every option while nobody has voted)'"""
    poll = _poll(api, ("X", "Y", "Z"))
    results = _results(api, poll)
    assert results["total"] == 0
    assert [(r["option"], r["votes"], r["percent"]) for r in results["results"]] == [("X", 0, 0), ("Y", 0, 0), ("Z", 0, 0)]


def test_results_keep_the_poll_s_order_not_the_count_order(api):
    """'the options in the order the poll lists them'"""
    poll = _poll(api, ("Low", "Mid", "High"))
    for n, option in enumerate(("High", "High", "Mid")):
        assert _vote(api, poll, f"voter{n}", option).status_code == 201
    assert [r["option"] for r in _results(api, poll)["results"]] == ["Low", "Mid", "High"]


def test_one_person_may_vote_in_different_polls(api):
    """'A person may vote in as many different polls as they like.'"""
    first, second = _poll(api), _poll(api)
    assert _vote(api, first, "Jo", "Saturday").status_code == 201
    assert _vote(api, second, "Jo", "Sunday").status_code == 201
