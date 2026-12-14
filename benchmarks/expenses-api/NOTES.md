# expenses-api: what it is for

Held out since 2026-12-02 (launch plan L2): Measure runs only (`MEASURE=1 loop.sh bench expenses-api`), never a
source of fixes until the release candidate is counted.

**What it probes.** Whether the harness turns a customer's prose into a working JSON service when the brief names no
route, no field spelling beyond its own words and no status code: a small CRUD collection plus one derived view
(totals per category) that must stay true after a fix or a delete, refusals that save nothing, a "does not exist"
answer, persistence across a restart, and a default (today's date) given only in passing.

**Left open on purpose**, as a customer leaves it: the paths, whether a fix is PATCH or PUT, the shape of the totals,
the date format, whether categories fold case, the order of the list. The tests accept any sensible answer to each.

**How the tests find the product** (`hidden/conftest.py`, the same file in `quality/`): the service starts the way the
harness starts every service it builds (`start.sh` with `PORT`, `HOST`, `DATA_DIR`) and is ready when it answers HTTP
at all. The collection is the first usual spelling (`/expenses`, `/api/expenses`, ...) that takes a probe expense and
lists it, else an "expense" path of the product's OpenAPI document; the totals are the first usual path (or an
OpenAPI GET path naming totals, a summary, categories, statistics or a report) whose answer holds the probe's category
with its amount in any usual shape. Amounts and totals are read in euros, or in cents when their own key (or the
wrapper holding them) names cents (`amount_cents`, `total_cents`, `cents`, `totals_cents`): the brief says "euros with
cents" but fixes no unit for the answer, so a product that takes `amount` in euros and answers integer cents under such
keys is read as one, and its numbers must still equal the expected euros. A bare number under an euro-style key is
never taken as cents. Success is any 2xx; a refusal or "does not exist" is any 4xx.

**Proven (2026-12-02):** `reference/` (standard library: `/expenses`, `/expenses/<id>`, `/totals` as
`{category: total}`, amounts kept in cents, a JSON file in `DATA_DIR`) scores 10/10 and 6/6 with `scripts/bench/score.py`,
no test changed. The four wrong references in `mutants.json` (a refused expense saved all the same, totals that keep a
deleted expense, a delete of a missing expense answered 204, nothing read back after a restart) each lose the tests
named in their `caught_by` (`tests/test_the_customer_briefs_tests_pass_a_right_product_and_fail_wrong_ones.py`).
**Proven (2026-12-15):** the reference changed to answer records as `amount_cents` and `/expenses/totals` as a list of
`{"category", "total_cents"}` rows (still taking `amount` in euros) scores 10/10 and 6/6 in the same test; the rig
before this reading scored that right product 0/10 and 0/6, as it did a delivered product of that shape.
