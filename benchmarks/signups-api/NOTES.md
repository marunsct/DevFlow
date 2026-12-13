# signups-api: what it is for

Held out since 2026-12-13: Measure runs only (`MEASURE=1 loop.sh bench signups-api`), never a source of fixes. One of
four second fresh prose briefs for a future frozen batch, in a domain and shape no other family shares.

**What it probes.** Whether the harness builds a JSON service whose core is a rule over time, not a collection with
filters: a fixed number of places, a waiting list kept first come first served, a place given up passed at once to the
first one waiting, a number derived from all of it (places still free) that must follow every sign-up and
cancellation, one sign-up per person per workshop (but any number of workshops), refusals that save nothing, "does not
exist" for a workshop and for a person not signed up, many sign-ups at once losing nobody, and persistence of the
waiting order across a restart.

**Left open on purpose:** every route (a sign-up under the workshop or a collection beside it), the spellings of the
places and the person's name, how a cancellation is asked for (by name or by a sign-up's id, in the path, the query or
the body, `DELETE` or `POST .../cancel`), how who has a place and who waits are shown (two lists, rows with a status or
a flag, positions), ids or names as keys, the status codes.

**How the tests find the product** (`hidden/conftest.py`, the same file in `quality/`): the service starts the way the
harness starts every service (`start.sh` with `PORT`, `HOST`, `DATA_DIR`), its output in a file. The product's OpenAPI
document, when served, is read first; then the usual spellings. The workshops are the first collection that takes a
probe workshop with a name and places under the usual spellings and lists it with that number; a sign-up is the first
path that takes a probe person so that some answer about the workshop shows them; who has a place and who waits is the
first answer (or pair of answers) showing the first of two people signed up for one place as placed and the second as
waiting; a cancellation is the first usual form that takes a probe person off and leaves the others, each form tried
on a workshop of its own; free places are a number under a key saying free, left, remaining or available. Success is
any 2xx, a refusal any 4xx. A part the rig cannot find fails with "rig could not find ...", naming what it tried.

**Proven (2026-12-13):** `tests/test_the_second_held_out_briefs_read_any_usual_shape.py` runs the hidden and quality
sets the way `scripts/bench/score.py` runs them on two right products written there - standard-library services, one
with `/workshops`, `name`/`places`, int ids, `attendees`/`waitlist` and `DELETE .../signups/{name}`; one with an OpenAPI
document, `/api/events` wrapped in an object, `title`/`capacity`, uuid ids, `/api/registrations` naming `event_id` and
`participant`, rows with a `state` and a `position`, a cancellation by the registration's id - which score 10/10 and
6/6 (the second also with `score.py` itself); one that does not pass a given-up place on, which loses exactly the two
hidden tests aimed at it; and an empty product, whose every test fails with "rig could not find start.sh". `reference/`
and `mutants.json` are still to be committed (`reference_pending`).
