"""Capability tests for league-api (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The tests share one service, so each makes teams of its own (a tag no other test uses) and reads only
those teams' rows. Proven both ways by `scripts/bench/check_added_tests.py league-api` (`capability-breaks.json`).
"""

import random
import uuid
from functools import cmp_to_key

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


def _expected(names, results):
    """The table the brief describes, worked out here from the results alone: team -> its row's numbers."""
    rows = {n: dict(played=0, won=0, drawn=0, lost=0, goals_for=0, goals_against=0) for n in names}
    for home, away, hg, ag in results:
        for team, scored, conceded in ((home, hg, ag), (away, ag, hg)):
            row = rows[team]
            row["played"] += 1
            row["goals_for"] += scored
            row["goals_against"] += conceded
            row["won" if scored > conceded else "drawn" if scored == conceded else "lost"] += 1
    for row in rows.values():
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
        row["points"] = 3 * row["won"] + row["drawn"]
    return rows


def _league(api, rng, names, matches):
    """Records `matches` random results among `names` (small scores, so many teams end level) and returns them."""
    results = []
    for _ in range(matches):
        home, away = rng.sample(names, 2)
        hg, ag = rng.randint(0, 2), rng.randint(0, 2)
        assert _match(api, home, away, hg, ag).status_code == 201
        results.append((home, away, hg, ag))
    return results


def test_a_name_given_as_null_is_no_name(api):
    """A product that turns the value into text stores a team called "null".

    Brief: "Refuse a missing name with 400"
    """
    before = len(api.get("/teams").json())
    assert api.post("/teams", json={"name": None}).status_code == 400
    assert len(api.get("/teams").json()) == before
    assert "null" not in [str(team.get("name")).lower() for team in api.get("/teams").json()]


def test_goals_that_are_missing_or_not_numbers_are_refused_and_nothing_saved(api):
    """The quality set refuses -1 and 1.5; here the goals are missing, null, true or a list.

    Brief: "Refuse with 400, and save nothing, a match naming a team we don't have, a team playing itself, or goals
    that aren't whole numbers of 0 or more."
    """
    tag = _tag()
    home, away = _team(api, f"Hosts {tag}"), _team(api, f"Guests {tag}")
    before = len(api.get("/matches").json())
    bodies = [{"home": home, "away": away, "home_goals": 1},
              {"home": home, "away": away, "away_goals": 1},
              {"home": home, "away": away, "home_goals": None, "away_goals": 0},
              {"home": home, "away": away, "home_goals": True, "away_goals": 0},
              {"home": home, "away": away, "home_goals": 0, "away_goals": [2]}]
    for body in bodies:
        assert api.post("/matches", json=body).status_code == 400, body
    assert len(api.get("/matches").json()) == before
    assert all(row["played"] == 0 for row in _rows(api, {home, away}))


def test_a_team_playing_itself_written_in_other_capitals_is_refused(api):
    """"Red Lions" and "red lions" are one team, so a match between them is a team playing itself (or names a team
    we don't have): refused either way.

    Brief: "Refuse with 400, and save nothing, a match naming a team we don't have, a team playing itself"
    """
    name = _team(api, f"Mirror {_tag()}")
    before = len(api.get("/matches").json())
    assert _match(api, name, name.lower(), 1, 0).status_code == 400
    assert _match(api, name.upper(), name, 0, 2).status_code == 400
    assert len(api.get("/matches").json()) == before
    assert _rows(api, {name})[0]["played"] == 0


def test_an_away_win_is_three_points_to_the_away_team(api):
    """The hidden set's winners all play at home.

    Brief: "A win is worth 3 points, a draw 1, a loss 0."
    """
    tag = _tag()
    hosts, visitors = _team(api, f"Hosts {tag}"), _team(api, f"Visitors {tag}")
    assert _match(api, hosts, visitors, 0, 2).status_code == 201
    rows = {row["team"]: row for row in _rows(api, {hosts, visitors})}
    assert (rows[visitors]["won"], rows[visitors]["lost"], rows[visitors]["points"]) == (1, 0, 3), rows[visitors]
    assert (rows[hosts]["won"], rows[hosts]["lost"], rows[hosts]["points"]) == (0, 1, 0), rows[hosts]
    assert [row["team"] for row in _rows(api, {hosts, visitors})] == [visitors, hosts]


def test_every_row_adds_up_over_many_results(api):
    """Forty results among eight teams, every number of every row against the same table worked out here.

    Brief: "`GET /table` answers the league table as a list of rows, one per team, each `{"team", "played", "won",
    "drawn", "lost", "goals_for", "goals_against", "goal_difference", "points"}`."
    """
    tag, rng = _tag(), random.Random(2338)
    names = [_team(api, f"Side {n} {tag}") for n in range(8)]
    expected = _expected(names, _league(api, rng, names, 40))
    rows = _rows(api, set(names))
    assert sorted(row["team"] for row in rows) == sorted(names), "one row per team"
    keys = ("played", "won", "drawn", "lost", "goals_for", "goals_against", "goal_difference", "points")
    wrong = [(row["team"], {k: row[k] for k in keys}) for row in rows
             if {k: row[k] for k in keys} != expected[row["team"]]]
    assert wrong == [], (wrong, expected)


def test_the_whole_table_is_in_the_brief_s_order_over_many_results(api):
    """Ten teams, thirty low-scoring results (many teams level), the order against the brief's four rules.

    Brief: "The table is ordered by points, most first; teams level on points are ordered by goal difference, then by
    goals scored, and teams still level by name from A to Z."
    """
    tag, rng = _tag(), random.Random(22)
    names = [_team(api, f"{tag} {letter}") for letter in "JDAHBGECIF"]
    expected = _expected(names, _league(api, rng, names, 30))

    def ahead(a, b):
        ra, rb = expected[a], expected[b]
        for key in ("points", "goal_difference", "goals_for"):
            if ra[key] != rb[key]:
                return rb[key] - ra[key]
        return -1 if a < b else 1

    order = sorted(names, key=cmp_to_key(ahead))
    assert [row["team"] for row in _rows(api, set(names))] == order


def test_name_order_from_a_to_z_does_not_put_capitals_first(api):
    """From A to Z, "apple" comes before "Banana"; an order by character codes puts every capital first.

    Brief: "and teams still level by name from A to Z."
    """
    tag = _tag()
    banana, apple, cherry = (_team(api, f"{tag} {n}") for n in ("Banana", "apple", "Cherry"))
    assert [row["team"] for row in _rows(api, {banana, apple, cherry})] == [apple, banana, cherry]


def test_a_team_added_after_the_last_match_survives_a_restart(service, api):
    """The hidden restart test adds its teams before its match; here a team comes after it.

    Brief: "Nothing may be lost when it restarts."
    """
    tag = _tag()
    home, away = _team(api, f"Early {tag}"), _team(api, f"Rivals {tag}")
    assert _match(api, home, away, 1, 3).status_code == 201
    late = _team(api, f"Latecomers {tag}")
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert late in [team["name"] for team in fresh.get("/teams").json()]
        found = [m for m in fresh.get("/matches").json() if m["home"] == home]
        assert [(m["away"], m["home_goals"], m["away_goals"]) for m in found] == [(away, 1, 3)]
        assert [row["team"] for row in _rows(fresh, {home, away, late})] == [away, late, home]
        assert fresh.post("/teams", json={"name": late.upper()}).status_code == 409
