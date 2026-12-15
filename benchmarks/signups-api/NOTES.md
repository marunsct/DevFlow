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
probe workshop with a name and places under the usual spellings and lists it with that number (at the top of its row
or inside it, `"places": {"total": 7, "free": 7}`); a sign-up is the first path that takes a probe person so that some
answer about the workshop shows them; who has a place and who waits is the first answer (or pair of answers, the
workshop's sign-ups, `{workshop}/waitlist`, `{workshop}/roster`, ...) showing the first of two people signed up for
one place as placed and the second as waiting; a cancellation is the first usual form that takes a probe person off
and leaves the others, each form tried on a workshop of its own (by name or by the sign-up's id, under the workshop or
at a collection of sign-ups of its own such as `DELETE /signups/{id}`; the id is the one the sign-up's answer gives the
person, never the workshop's); free places are a number under a key saying free, left, remaining or available. An answer inside a
common envelope (`{"ok": true, "data": ...}`, `success`, a `status` of `ok` or a 2xx code, a lone `data`, with
`meta` or `message` beside it) is read from its `data`; a failed envelope and any other answer are read as they are.
Success is any 2xx, a refusal any 4xx. A part the rig cannot find fails with "rig could not find ...", naming what it tried.

**Proven (2026-12-13):** `tests/test_the_second_held_out_briefs_read_any_usual_shape.py` runs the hidden and quality
sets the way `scripts/bench/score.py` runs them on two right products written there - standard-library services, one
with `/workshops`, `name`/`places`, int ids, `attendees`/`waitlist` and `DELETE .../signups/{name}`; one with an OpenAPI
document, `/api/events` wrapped in an object, `title`/`capacity`, uuid ids, `/api/registrations` naming `event_id` and
`participant`, rows with a `state` and a `position`, a cancellation by the registration's id - which score 10/10 and
6/6 (the second also with `score.py` itself); one that does not pass a given-up place on, which loses exactly the two
hidden tests aimed at it; and an empty product, whose every test fails with "rig could not find start.sh". `reference/`
and `mutants.json` are still to be committed (`reference_pending`).

**Widened 2026-12-15** (audit after two other rigs scored right products 0): a service with no OpenAPI document was read
only at the paths the rig guessed, so a correct product showing who has a place at `{workshop}/roster` (as one of the
two delivered products does, found there only through its OpenAPI document), cancelling at `/signups/{id}` after
signing up under the workshop, or listing its places as `{"total": n, "free": m}` would have scored near 0. Three more
right products in the same test, one per shape, score 10/10 and 6/6 and fail on the rig before; a reader test holds the
sign-up's id to its own, not its workshop's. Rescored with `score.py`, both stored products score 10/10 and 6/6 before
and after.

**Widened again 2026-12-15** (audit of a delivered product the rig scored 0): a product answering every request inside
`{"ok": true, "data": ...}` - its list of workshops as `{"ok": true, "data": {"workshops": [...]}}`, a refusal as
`{"ok": false, "error": {...}}` - was read at the envelope, so no list, id or free places were found and every test
failed with "rig could not find a collection of workshops". Given the start file its setup lacked, that product scores
0/10 and 0/6 on the rig before and 10/10 and 6/6 after. A sixth right product in the same test answers inside the
envelope and scores 10/10 and 6/6 on the rig after (it failed before); a reader test holds the envelope's shapes and
the answers that only look like one (a sign-up's own `status` beside its `data`, a record with a `data` field, a
failed envelope) to being read as they are. The product with one bug still loses exactly the two tests aimed at it.
