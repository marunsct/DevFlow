"""Hidden tests for the change: removing a match, a team's matches and the form column (brief.md's Interface)."""

import uuid

import httpx


def _tag():
    return uuid.uuid4().hex[:6]


def _team(api, name):
    answer = api.post("/teams", json={"name": name})
    assert answer.status_code == 201, answer.text
    return name


def _match(api, home, away, home_goals, away_goals):
    answer = api.post("/matches", json={"home": home, "away": away, "home_goals": home_goals, "away_goals": away_goals})
    assert answer.status_code == 201, answer.text
    return answer.json()


def _row(api, name):
    table = api.get("/table")
    assert table.status_code == 200, table.text
    rows = [row for row in table.json() if row["team"] == name]
    assert len(rows) == 1, rows
    return rows[0]


def test_a_removed_match_is_gone_and_no_longer_counted(service, api):
    tag = _tag()
    home, away = _team(api, f"Oak {tag}"), _team(api, f"Elm {tag}")
    kept = _match(api, home, away, 1, 1)
    wrong = _match(api, home, away, 5, 0)
    assert isinstance(wrong["id"], int) and wrong["id"] != kept["id"]
    assert api.delete(f"/matches/{wrong['id']}").status_code == 204
    assert wrong["id"] not in [m["id"] for m in api.get("/matches").json()]
    row = _row(api, home)
    assert (row["played"], row["won"], row["drawn"], row["points"], row["goals_for"]) == (1, 0, 1, 1, 1)
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert wrong["id"] not in [m["id"] for m in fresh.get("/matches").json()]
        assert kept["id"] in [m["id"] for m in fresh.get("/matches").json()]
        assert _row(fresh, home)["played"] == 1


def test_a_match_removed_twice_is_404_the_second_time_and_ids_stay_unique(api):
    tag = _tag()
    home, away = _team(api, f"Fir {tag}"), _team(api, f"Yew {tag}")
    first, middle, _last = (_match(api, home, away, n, 0) for n in (1, 2, 3))
    assert api.delete(f"/matches/{middle['id']}").status_code == 204
    before = api.get("/matches").json()
    assert api.delete(f"/matches/{middle['id']}").status_code == 404
    assert api.get("/matches").json() == before
    _match(api, away, home, 0, 0)
    ids = [m["id"] for m in api.get("/matches").json()]
    assert len(ids) == len(set(ids)) and first["id"] in ids


def test_the_team_filter_lists_only_that_team_s_matches_in_order(api):
    tag = _tag()
    a, b, c = (_team(api, f"{n} {tag}") for n in ("Rowan", "Hazel", "Alder"))
    first = _match(api, a, b, 1, 0)
    _match(api, b, c, 2, 2)
    second = _match(api, c, a, 0, 3)
    found = api.get("/matches", params={"team": a})
    assert found.status_code == 200
    assert [m["id"] for m in found.json()] == [first["id"], second["id"]]
    assert len(api.get("/matches").json()) >= 3


def test_the_team_filter_ignores_capitals(api):
    tag = _tag()
    a, b = _team(api, f"Red Lions {tag}"), _team(api, f"Grey Wolves {tag}")
    made = _match(api, b, a, 2, 1)
    for asked in (a.lower(), a.upper()):
        assert [m["id"] for m in api.get("/matches", params={"team": asked}).json()] == [made["id"]]


def test_the_form_is_the_last_five_results_oldest_first(api):
    tag = _tag()
    us, them, fresh = _team(api, f"Larch {tag}"), _team(api, f"Pine {tag}"), _team(api, f"Spruce {tag}")
    for home_goals, away_goals in ((0, 1), (2, 0), (1, 1), (3, 0), (0, 2), (4, 4)):
        _match(api, us, them, home_goals, away_goals)
    assert _row(api, us)["form"] == "WDWLD"
    assert _row(api, them)["form"] == "LDLWD"
    assert _row(api, fresh)["form"] == ""
    short = _team(api, f"Willow {tag}")
    _match(api, them, short, 2, 1)
    assert _row(api, short)["form"] == "L"
