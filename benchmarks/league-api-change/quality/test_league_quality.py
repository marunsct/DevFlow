"""Quality tests for the league-api benchmark (held out, first contact): the brief's stated rules at their edges.

Each holds the product to a sentence of the brief; none asks for anything the brief does not say.
"""

import uuid


def _tag():
    return uuid.uuid4().hex[:6]


def _team(api, name):
    answer = api.post("/teams", json={"name": name})
    assert answer.status_code == 201, answer.text
    return name


def _match(api, home, away, home_goals, away_goals):
    return api.post("/matches", json={"home": home, "away": away, "home_goals": home_goals, "away_goals": away_goals})


def _rows(api, names):
    return [row for row in api.get("/table").json() if row["team"] in names]


def test_a_name_taken_in_other_capitals_is_refused(api):
    """'"Red Lions" and "red lions" are the same name. Refuse ... a name already taken with 409.'"""
    name = _team(api, f"Red Lions {_tag()}")
    assert api.post("/teams", json={"name": name.lower()}).status_code == 409
    assert api.post("/teams", json={"name": name.upper()}).status_code == 409


def test_a_name_of_only_spaces_is_refused(api):
    """'A team needs a name (a name of only spaces is no name) ... Refuse a missing name with 400'"""
    before = len(api.get("/teams").json())
    for body in ({"name": "   "}, {"name": ""}, {}):
        assert api.post("/teams", json=body).status_code == 400, body
    assert len(api.get("/teams").json()) == before


def test_goals_that_are_not_whole_numbers_of_0_or_more_are_refused_and_nothing_saved(api):
    """'Refuse with 400, and save nothing, ... goals that aren't whole numbers of 0 or more.'"""
    tag = _tag()
    home, away = _team(api, f"Hosts {tag}"), _team(api, f"Guests {tag}")
    before = len(api.get("/matches").json())
    for home_goals, away_goals in ((-1, 0), (2, -3), (1.5, 0), (0, 2.25)):
        assert _match(api, home, away, home_goals, away_goals).status_code == 400, (home_goals, away_goals)
    assert len(api.get("/matches").json()) == before
    assert all(row["played"] == 0 for row in _rows(api, {home, away}))


def test_a_team_playing_itself_is_refused(api):
    """'Refuse with 400, and save nothing, ... a team playing itself'"""
    name = _team(api, f"Solo {_tag()}")
    before = len(api.get("/matches").json())
    assert _match(api, name, name, 1, 0).status_code == 400
    assert len(api.get("/matches").json()) == before


def test_teams_level_on_points_and_goal_difference_are_ordered_by_goals_scored(api):
    """'teams level on points are ordered by goal difference, then by goals scored'"""
    tag = _tag()
    fewer, more, x, y = (_team(api, f"{n} {tag}") for n in ("Fewer", "More", "X", "Y"))
    assert _match(api, fewer, x, 2, 0).status_code == 201
    assert _match(api, more, y, 4, 2).status_code == 201
    assert [row["team"] for row in _rows(api, {fewer, more})] == [more, fewer]


def test_teams_still_level_are_ordered_by_name_from_a_to_z(api):
    """'and teams still level by name from A to Z.'"""
    tag = _tag()
    zulu, alpha = _team(api, f"{tag} Zulu"), _team(api, f"{tag} Alpha")
    assert _match(api, zulu, alpha, 1, 1).status_code == 201
    assert [row["team"] for row in _rows(api, {zulu, alpha})] == [alpha, zulu]
