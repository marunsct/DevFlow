# roombook-api-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the roombook-api reference, `.rig-check/roombook-api/reference`, copied unchanged) and a change brief. Held out since
2026-12-22 (`held_out_since`), as its base family is: Measure runs only, never a source of fixes.

**What it probes.** Whether the harness changes a working Python service it did not write without breaking it: a new
optional field on an existing record with its own validation and a `null` default for data stored before (`capacity`
on a room, refused unless a whole number of 1 or more, nothing saved), a new optional field on another record checked
against the first (`people` on a booking, refused over the room's capacity, any number for a room without one), and a
new route that must reuse the service's existing rules (`PATCH /bookings/{id}`: the same 400 for times that end
before they start or on another day, the same 409 for an overlap, though not with the booking's own old time; a
refused change changes nothing; 404 for an unknown booking; the old time free again), all kept across a restart,
while every existing request answers as it did.

**Left open on purpose:** the error bodies, the storage, whether `PATCH` checks the room's capacity again (no test
moves a booking with `people`), extra fields.

**Tests.** `hidden/` is roombook-api's ten hidden tests and its `conftest.py`, unchanged, plus `test_the_change.py`
(six tests written from `brief.md` alone). `quality/` is roombook-api's quality set, unchanged. roombook-api's
capability set is not part of this rig.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/roombook-api-change <out>`:
- `base/`: 10 of 16 hidden (every old test, no new one), quality 5 of 5.
- `reference/` (base + the change, standard library): 16 of 16 hidden, quality 5 of 5.
