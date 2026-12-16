# tipsplit-page: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
tipsplit-page`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool.
One of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares: a page with no server and no stored data whose core is arithmetic that follows
the fields as they are typed.

**What it probes.** Whether the harness builds a static page from a person's prose that names its labels: defaults in
two fields, a tip and a total to two decimals, a share rounded up (never to the nearest cent), results that change on
every keystroke with no button, a refusal that empties the results and says why (an empty or negative bill, a negative
tip, a number of people that is zero or not whole), a tip of 0 and a bill with cents taken, a 375 px wide screen with no
sideways scrolling.

**Spelled out by the brief** (so the rig reads them as written): the fields' labels `Bill`, `Tip %` and `People`, the
results' names, the ids `tip`, `total`, `each` and `message`, two decimals, the rounding rule with a worked example.

**Left open on purpose:** the kind of field (a number or a text field), the layout, a currency sign or words beside an
amount, the message's wording, what the page shows before a bill is typed, how a tip with a fraction of a cent is shown
(no test uses one).

**An edge the rig holds on purpose:** amounts are compared to the cent, so a page that rounds a share up without
first removing the float error of its own sums (`100 * 0.15` is `15.000000000000002`, so a total of 115 "rounded up"
becomes 115.01) loses the hidden tests that read a share. That is a wrong number on the user's screen, which the brief's
own example (115.00 for 3 people is 38.34 each) rules out; it is not loosened.

**How the tests use the page** (`hidden/tipsplit.mjs`, the same file in `quality/`): the page is served as static files,
as `scripts/bench/score.py` serves a `browser_app`. Each field is found by its accessible label, exactly; a value is set
with `fill` (one input event), and the typing test types key by key and never leaves the field. A result counts when its
element's text holds the amount as a number of its own (`115.00`, also inside `$115.00` or `115.00 each`); an empty
result is one with no digit. A missing field fails within a few seconds with "rig could not find a field labelled ...".

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py tipsplit-page --check` scores `.rig-check/tipsplit-page/`
with `score.py` (Playwright 1.64.0): the reference (one HTML file) passes 9/9 and 5/5; the broken page (each share
rounded to the nearest cent, zero people taken and shown as Infinity) fails exactly the round-up hidden test and the
zero-people quality test; an empty product fails every test with "rig could not find a field labelled "Bill"".
Recorded in `reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
