# league-api: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
league-api`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool. One
of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares, and a service in JavaScript.

**What it probes.** Whether the harness builds a Node JSON service whose core is a table derived from every recorded
result: points for a win and a draw, played/won/drawn/lost and goals per team, a four-level order (points, goal
difference, goals scored, name A to Z), a team with no match shown with zeros; refusals that save nothing (a team we
don't have, a team playing itself, goals that are not whole numbers of 0 or more); team names unique without regard to
capitals; persistence across a restart.

**Spelled out by the brief** (so the rig reads them as written): `start.sh` with `PORT` and `DATA_DIR`, every route,
the request fields, the table row's keys and every status code the tests check (201, 400, 409).

**Left open on purpose:** a match's id and any extra fields, the shape of `GET /teams` rows beyond `name`, the storage,
packages from npm or none, the answer to `GET /`.

**How the tests reach the product** (`hidden/conftest.py`, the same file in `quality/`): `sh start.sh` with `PORT`,
`HOST=127.0.0.1` and `DATA_DIR`, its output written to a file; the service is up once it answers anything on its port.
The tests share one service, so each makes teams named with a tag of its own and reads only its own teams' rows, in the
order the table gives them (a whole table in the brief's order is in that order on any part of it).

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py league-api --check` scores `.rig-check/league-api/`
with `score.py`: the reference (Node's own `http`, a JSON file) passes 9/9 and 6/6; the broken product (a draw worth
nothing, level teams by name Z to A) fails exactly the points hidden test and the name-order quality test; an empty
product fails every test with "rig could not find start.sh". Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.

**Capability set (2026-12-22, combined plan item 6):** `capability/` (8 tests, proven both ways by
`scripts/bench/check_added_tests.py league-api` with `capability-breaks.json`). Writing it found the reference ordering
teams still level with `<` on the names, which puts every capital before every small letter ("Banana" before "apple"),
not "from A to Z"; the reference now uses `localeCompare` and still passes 9/9 and 6/6 (`rig_check.py`). The same
one-line fix is in `benchmarks/league-api-change/base` and `reference`.
