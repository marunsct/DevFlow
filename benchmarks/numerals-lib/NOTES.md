# numerals-lib: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
numerals-lib`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool.
One of ten briefs written for Q6 of the launch-readiness review
(`reports/reviews/2026-12-16-fable-launch-readiness-review.md`, C5), in a domain no other family shares.

**What it probes.** Whether the harness builds an importable library that reads strictly as well as it writes: Roman
numerals 1-3999 in the standard subtractive form, every number surviving a round trip, any case accepted on reading,
and a ValueError for everything the brief names as wrong - out-of-range and non-int numbers (bools and whole floats
too), four of a kind, the subtractive pairs other than the six, repeated V/L/D, forms such as IIX or IVI that to_roman
would never write, empty text, other characters and non-text.

**Spelled out by the brief** (so the rig reads them as written): the package `numerals`, the functions `to_roman` and
`from_roman`, their return types and every ValueError case.

**Left open on purpose:** how the reading is validated (a pattern, a round trip, rules), the module layout, the error
messages.

**How the tests reach the product** (`hidden/conftest.py`, the same file in `quality/`): `numerals` is imported from the
product's folder or its `src/`, inside a fixture, so a product without the package fails every test with "rig could
not import the package numerals ..." and the report still lists each test.

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py numerals-lib --check` scores `.rig-check/numerals-lib/`
with `score.py`: the reference (standard library) passes 8/8 and 6/6; the broken product (to_roman writes MMMM past 3999;
from_roman adds and subtracts any letters without checking the form) fails exactly the two hidden tests aimed at it
(past 3999, four of a kind) and the three quality tests on the form (the six pairs, MMMM, forms to_roman never writes);
an empty product fails every test with "rig could not import the package numerals". Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
