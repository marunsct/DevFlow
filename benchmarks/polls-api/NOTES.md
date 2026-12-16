# polls-api: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
polls-api`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool. One
of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares.

**What it probes.** Whether the harness builds a JSON service whose core is a count derived from records under three
refusal rules: a poll with at least two different options, one vote per person per poll with names compared without
regard to capitals, no votes once a poll is closed; results in the poll's own order with each share rounded to one
decimal place, zero before anyone votes; persistence across a restart.

**Spelled out by the brief** (so the rig reads them as written): `start.sh` with `PORT` and `DATA_DIR`, every route,
the request and answer fields, and every status code the tests check (201, 200, 400, 404, 409).

**Left open on purpose:** the id's type and form (the tests only send it back), the storage, the framework, extra fields
in an answer, the answer to `GET /`.

**How the tests reach the product** (`hidden/conftest.py`, the same file in `quality/`): `sh start.sh` with `PORT`,
`HOST=127.0.0.1` and `DATA_DIR`, its output written to a file; the service is up once it answers anything on its port.
An unknown poll is asked for by a number no poll has (`987654321`), so an integer-id product answers 404, not a
validation error.

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py polls-api --check` scores `.rig-check/polls-api/`
with `score.py`: the reference (standard library, a JSON file) passes 9/9 and 6/6; the broken product (it takes votes
on a closed poll and tells "Anna" from "anna") fails exactly the closed-poll hidden test and the capitals quality test;
an empty product fails every test with "rig could not find start.sh". Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
