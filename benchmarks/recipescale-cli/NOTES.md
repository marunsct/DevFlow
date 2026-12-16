# recipescale-cli: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
recipescale-cli`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool.
One of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares.

**What it probes.** Whether the harness builds a Python command that rewrites a text file line by line under exact
output rules: a `serves N` header, a leading quantity in three spellings (whole, decimal, fraction) scaled by M/N,
printed rounded (not cut off) to two decimal places without trailing zeros, everything after the quantity kept byte for
byte (spaces and other numbers included), lines without a quantity unchanged, a JSON form, and three refusals (no
valid `serves` line, a bad `--serves`, a missing file) with a short error, a failing exit and no traceback.

**Spelled out by the brief** (so the rig reads them as written): `python -m recipescale <file> --serves M`, `--json`
with `serves` and `lines`, the printed output line for line, the number format by example.

**Left open on purpose:** how the arithmetic is done (floats, decimals or fractions; the test data avoid half-way
cases), the wording of the error messages, how `--serves` is refused.

**How the tests run the product** (`hidden/conftest.py`, the same file in `quality/`): `python -m recipescale` with
the scorer's interpreter, the product's folder and its `src/` on the import path, in a folder of its own. Printed lines
are compared as written, ignoring only spaces at the end of a line and empty lines after the last one. A product with
no `recipescale` module fails every test with "rig could not find the program", before any check of an exit code.

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py recipescale-cli --check` scores
`.rig-check/recipescale-cli/` with `score.py`: the reference (standard library, `fractions`) passes 9/9 and 4/4; the
broken product (fractions left as written, quantities cut off at two places instead of rounded) fails exactly the
fraction hidden test and the rounding quality test; an empty product fails every test. Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
