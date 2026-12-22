"""Hidden acceptance tests for the league-api benchmark (held out, first contact), written from brief.md alone.

The brief names every route, field and status code. The tests share one service, so each makes teams of its own (a
name with a tag no other test uses) and reads only those teams' rows, in the order the table gives them.
"""

import uuid

import httpx


def _tag():
    return uuid.uuid4().hex[:6]


def _team(api, name):
    answer = api.post("/teams", json={"name": name})
    assert answer.status_code == 201, answer.text
    return name


def _match(api, home, away, home_goals, away_goals):
    return api.post("/matches", json={"home": home, "away": away, "home_goals": home_goals, "away_goals": away_goals})


def _rows(api, names):
    table = api.get("/table")
    assert table.status_code == 200, table.text
    return [row for row in table.json() if row["team"] in names]


def test_adds_a_team_and_lists_it(api):
    name = f"Red Lions {_tag()}"
    answer = api.post("/teams", json={"name": name})
    assert answer.status_code == 201 and answer.json()["name"] == name
    assert name in [team["name"] for team in api.get("/teams").json()]


def test_a_name_already_taken_is_refused(api):
    name = _team(api, f"Blue Owls {_tag()}")
    assert api.post("/teams", json={"name": name}).status_code == 409
    assert [team["name"] for team in api.get("/teams").json()].count(name) == 1


def test_records_a_match_and_lists_it(api):
    tag = _tag()
    home, away = _team(api, f"Home {tag}"), _team(api, f"Away {tag}")
    assert _match(api, home, away, 3, 1).status_code == 201
    found = [m for m in api.get("/matches").json() if m["home"] == home]
    assert len(found) == 1
    assert (found[0]["away"], found[0]["home_goals"], found[0]["away_goals"]) == (away, 3, 1)


def test_a_win_is_three_points_a_draw_one_and_a_loss_none(api):
    tag = _tag()
    a, b, c = (_team(api, f"{n} {tag}") for n in ("Ash", "Birch", "Cedar"))
    assert _match(api, a, b, 2, 0).status_code == 201
    assert _match(api, b, c, 1, 1).status_code == 201
    rows = {row["team"]: row for row in _rows(api, {a, b, c})}
    assert (rows[a]["played"], rows[a]["won"], rows[a]["drawn"], rows[a]["lost"], rows[a]["points"]) == (1, 1, 0, 0, 3)
    assert (rows[b]["played"], rows[b]["won"], rows[b]["drawn"], rows[b]["lost"], rows[b]["points"]) == (2, 0, 1, 1, 1)
    assert (rows[c]["played"], rows[c]["won"], rows[c]["drawn"], rows[c]["lost"], rows[c]["points"]) == (1, 0, 1, 0, 1)
    assert (rows[b]["goals_for"], rows[b]["goals_against"], rows[b]["goal_difference"]) == (1, 3, -2)


def test_the_table_is_ordered_by_points_most_first(api):
    tag = _tag()
    low, top, mid = (_team(api, f"{n} {tag}") for n in ("Low", "Top", "Mid"))
    assert _match(api, top, low, 1, 0).status_code == 201
    assert _match(api, top, mid, 1, 0).status_code == 201
    assert _match(api, mid, low, 1, 0).status_code == 201
    assert [row["team"] for row in _rows(api, {low, top, mid})] == [top, mid, low]


def test_teams_level_on_points_are_ordered_by_goal_difference(api):
    tag = _tag()
    small, big, x, y = (_team(api, f"{n} {tag}") for n in ("Small", "Big", "X", "Y"))
    assert _match(api, small, x, 1, 0).status_code == 201
    assert _match(api, big, y, 4, 0).status_code == 201
    assert [row["team"] for row in _rows(api, {small, big})] == [big, small]


def test_a_match_naming_a_team_we_do_not_have_is_refused_and_nothing_saved(api):
    home = _team(api, f"Known {_tag()}")
    before = len(api.get("/matches").json())
    assert _match(api, home, f"Ghosts {_tag()}", 2, 1).status_code == 400
    assert _match(api, f"Ghosts {_tag()}", home, 2, 1).status_code == 400
    assert len(api.get("/matches").json()) == before
    assert _rows(api, {home})[0]["played"] == 0


def test_a_team_that_has_not_played_is_in_the_table_with_zeros(api):
    name = _team(api, f"Newcomers {_tag()}")
    rows = _rows(api, {name})
    assert len(rows) == 1
    keys = ("played", "won", "drawn", "lost", "goals_for", "goals_against", "goal_difference", "points")
    assert all(rows[0][key] == 0 for key in keys), rows[0]


def test_teams_and_results_survive_a_restart(service, api):
    tag = _tag()
    home, away = _team(api, f"Keep {tag}"), _team(api, f"Stay {tag}")
    assert _match(api, home, away, 2, 1).status_code == 201
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        rows = {row["team"]: row for row in _rows(fresh, {home, away})}
        assert rows[home]["points"] == 3 and rows[away]["points"] == 0 and rows[home]["goals_for"] == 2
        assert fresh.post("/teams", json={"name": home}).status_code == 409
