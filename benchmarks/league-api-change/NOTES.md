# league-api-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the league-api reference, `.rig-check/league-api/reference`, copied unchanged) and a change brief. Held out since
2026-12-22 (`held_out_since`), as its base family is: Measure runs only, never a source of fixes.

**What it probes.** Whether the harness changes a working Node service it did not write without breaking it: a new
route that removes a match (204, 404 for an id no match has, the table no longer counting it, also after a restart;
ids that stay unique after a removal), a query filter on an existing route (only one team's matches, in recorded order,
the name matched without regard to capitals) and a new key on every table row (`form`, the last five results oldest
first), while every route, answer and refusal of the base stays as it was.

**Tests.** `hidden/` is league-api's nine hidden tests and its `conftest.py`, unchanged, plus `test_the_change.py`
(five tests written from `brief.md` alone). `quality/` is league-api's quality set, unchanged.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/league-api-change <out>`:
- `base/`: 9 of 14 hidden (every old test, no new one), quality 6 of 6.
- `reference/` (base + the change, Node's own `http`): 14 of 14 hidden, quality 6 of 6.
