# pantry-api: what it is for

Held out since 2026-12-11: Measure runs only (`MEASURE=1 loop.sh bench pantry-api`), never a source of fixes. Written
for the release go/no-go as one of two fresh prose briefs the harness was never tuned on.

**What it probes.** Whether the harness turns a customer's prose into a working JSON service when the brief names no
route, no status code and only some field names: a collection with a closed set of places, a merge rule (the same name
in the same place adds to its quantity, in another place is a second item), two filtered views (one place; everything
at quantity 0), a summary per place that must follow every change and delete, refusals that save nothing, a "does not
exist" answer and persistence across a restart. A best-before date is mentioned only in passing.

**Left open on purpose**, as a customer leaves it: the paths, how a filter is asked for (a query or a path), whether a
change is PATCH or PUT, the shape of the summary and the shopping list, the best-before field's spelling and the order
of the list. The tests accept any sensible answer to each.

**How the tests find the product** (`hidden/conftest.py`, the same file in `quality/`): the service starts the way the
harness starts every service it builds (`start.sh` with `PORT`, `HOST`, `DATA_DIR`) and is ready when it answers HTTP
at all. Each part is found the first time a test needs it, so a missing part costs only the tests that use it: the
collection is the first usual spelling (`/items`, `/api/items`, `/stock`, ...) that takes a probe item and lists it,
else a path of the product's OpenAPI document; one place and the shopping list are the first query or path that lists
a probe item and leaves out its counterpart; the summary is the first usual path whose answer counts, for a place, the
things kept there and those run out of, in any usual shape (`{place: {...}}`, a list of rows naming the place, two maps
side by side; counts or lists). An item is addressed by its id when the product's records carry one, else by its name and
place, the brief's own rule: the way to change or delete it is the first usual form (name and place in the JSON body
on the collection, then in the query, then `{collection}/{name}?location=`, then `{collection}/{place}/{name}`) that
changes or deletes a probe item and leaves its namesake in another place alone. The summary is read as a change from before each test, since every test shares the
three places. Success is any 2xx; a refusal or "does not exist" is any 4xx.

**Proven (2026-12-11), not committed:** a throwaway standard-library reference (`/items`, `?location=`,
`/shopping-list`, `/summary` as `{place: {"items", "run_out"}}`, a JSON file in `DATA_DIR`, one lock) scored 10/10 and
6/6 with `scripts/bench/score.py`; a second one with every open choice taken the other way (`/api/stock` wrapped in an
object, `?place=`, `/api/shopping-list`, `/api/stats` as rows with lists, PUT only, `expiry_date`) also scored 10/10
and 6/6; an empty product scores 0/10 and 0/6. Seven wrong ones each lost exactly the hidden test aimed at them: no
merge, the place filter ignored, a shopping list of everything, a summary of quantities instead of things, any place
taken, a delete of a missing item answered 204, nothing kept across a restart. `reference/` and `mutants.json` are
still to be committed (`reference_pending` in `bench.json`).
