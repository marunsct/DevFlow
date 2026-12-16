# Five-a-side league

I run the Thursday five-a-side league at our sports hall and keep the table on a whiteboard that nobody can read. I'd
like a small backend service that a page on our club website can talk to over HTTP with JSON. It only runs on the
club's own network, so no logins.

I start it with `sh start.sh`; it should listen on 127.0.0.1 at the port in the `PORT` environment variable and keep
its data in the folder named by `DATA_DIR`. Nothing may be lost when it restarts.

`POST /teams` with `{"name": "Red Lions"}` adds a team and answers 201 with `{"name": "Red Lions"}`; `GET /teams` lists
them. A team needs a name (a name of only spaces is no name), and two teams can't share one: "Red Lions" and
"red lions" are the same name. Refuse a missing name with 400 and a name already taken with 409.

`POST /matches` with `{"home": "Red Lions", "away": "Blue Owls", "home_goals": 3, "away_goals": 1}` records a
result and answers 201; `GET /matches` lists them. Refuse with 400, and save nothing, a match naming a team we don't
have, a team playing itself, or goals that aren't whole numbers of 0 or more.

`GET /table` answers the league table as a list of rows, one per team, each
`{"team", "played", "won", "drawn", "lost", "goals_for", "goals_against", "goal_difference", "points"}`. A win is
worth 3 points, a draw 1, a loss 0. The table is ordered by points, most first; teams level on points are ordered by
goal difference, then by goals scored, and teams still level by name from A to Z. A team that hasn't played yet is in
the table with zeros everywhere.

JavaScript on Node, please. It can do without packages from npm, but use them if you want.
