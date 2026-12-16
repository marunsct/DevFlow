# roombook-api: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
roombook-api`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool.
One of ten briefs written for Q6 of the launch-readiness review
(`reports/reviews/2026-12-16-fable-launch-readiness-review.md`, C5), in a domain no other family shares.

**What it probes.** Whether the harness builds a JSON service whose core is an interval rule: no two bookings of one
room overlap in any way (partly, inside, around, the same times), a booking may start exactly when another ends,
rooms never clash with each other; a booking ends after it starts and on the same day; a room that does not exist is
404; a day's list holds that day only, earliest first; a cancelled booking frees its time; refusals save nothing;
persistence across a restart.

**Spelled out by the brief** (so the rig reads them as written): `start.sh` with `PORT` and `DATA_DIR`, every route,
the request and answer fields, the time format (`YYYY-MM-DDTHH:MM`, written back as given) and every status code the
tests check (201, 204, 400, 404, 409).

**Left open on purpose:** the ids' type and form (the tests send back what the product gave), the storage, the
framework, extra fields, how a room's name is validated (no test refuses a room).

**How the tests reach the product** (`hidden/conftest.py`, the same file in `quality/`): `sh start.sh` with `PORT`,
`HOST=127.0.0.1` and `DATA_DIR`, its output written to a file; the service is up once it answers anything on its port.
Each test books a room of its own. An unknown room or booking is named by `987654321`, in a booking's body of the same
type as the product's own room ids (a number for number ids, else text), so the answer is about a room that does not
exist, never a validation error about the id's type.

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py roombook-api --check` scores `.rig-check/roombook-api/`
with `score.py`: the reference (standard library, a JSON file) passes 10/10 and 5/5; the broken product (touching
bookings clash, a booking around another is let through) fails exactly the touching hidden test and the inside-or-around
quality test; an empty product fails every test with "rig could not find start.sh". Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
