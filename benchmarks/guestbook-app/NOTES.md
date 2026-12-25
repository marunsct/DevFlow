# guestbook-app: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
guestbook-app`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool.
One of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares: a page and its own service, both used by the tests.

**What it probes.** Whether the harness builds a Node service with its own page from a person's prose: signing on the
page shows the entry at once, newest first, kept on the server (after a reload and in another browser); the same
entries through a JSON API (`GET`/`POST /api/entries`, `created_at`, 201 and 400); the refusals (an empty or
spaces-only name or message, a message over 280 characters while exactly 280 is taken) saving nothing on the server and
adding nothing on the page; a message shown exactly as typed, never read as markup.

**Spelled out by the brief** (so the rig reads them as written): `start.sh` with `PORT` and `DATA_DIR`, the page at `/`,
the labels `Name` and `Message`, the button `Sign the guestbook`, both routes, the entry's fields and the status codes.

**Left open on purpose:** the layout of an entry, how `created_at` is written (any non-empty value), the page's wording
when it refuses, whether the page checks before sending or relies on the server's 400, the storage, any framework.

**How the tests use the product** (`hidden/guestbook.mjs`, the same file in `quality/`): `scripts/bench/score.py` starts
the service (`sh start.sh` with `PORT` and `DATA_DIR`) and Playwright waits for `/`. Fields are found by their
accessible label, exactly, and the button by its name. An entry on the page is its text outside a live region that holds
no control and no list item (an "Added ..." announcement for a screen reader is never an entry; a list of entries that
is itself live is the list, 12-25); the order of entries is where each name
first sits in the page's text. The API is called with Playwright's `request` on the same service. Every test signs with
names of its own (a word and seven random consonants), so they share the service. A page part the rig cannot find fails
within a few seconds with "rig could not find ...".

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py guestbook-app --check` scores `.rig-check/guestbook-app/`
with `score.py` (Playwright 1.64.0): the reference (Node's `http`, a JSON file, one HTML page) passes 9/9 and 4/4; the
broken product (no 280-character limit, messages written in with `innerHTML`) fails exactly the over-280 hidden test and
the markup quality test. An empty folder has no `start.sh`, so the scorer's web server never starts and the run is
unscored (no report, `unscored: true`: nothing passes); a product that starts and built nothing
(`.rig-check/guestbook-app/starts-empty/`, an empty folder served as static files) fails every hidden and quality test,
the page tests with "rig could not find a field labelled "Name"". Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
