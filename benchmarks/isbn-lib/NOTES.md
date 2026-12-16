# isbn-lib: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
isbn-lib`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool. One
of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares.

**What it probes.** Whether the harness builds an importable library whose core is two check-digit rules stated in
words (weights 10 down to 1, sum divisible by 11; weights 1, 3, 1, 3, sum divisible by 10): separators ignored, X (or x)
for ten only in an ISBN-10's last place, any other letter or length refused, conversion both ways with a new check
digit, an X written when an ISBN-10's check digit is ten, a 979 number that has no ISBN-10, and ValueError for every
invalid input to a conversion.

**Spelled out by the brief** (so the rig reads them as written): the package `isbn`, the three functions
`is_valid`, `to_isbn13`, `to_isbn10`, their arguments, return values (True/False; text without separators) and the
ValueError cases.

**Left open on purpose:** the module layout inside the package, extra helpers, the error messages.

**How the tests reach the product** (`hidden/conftest.py`, the same file in `quality/`): `isbn` is imported from the
product's folder or its `src/`, inside a fixture, so a product without the package fails every test with "rig could
not import the package isbn ..." and the report still lists each test. The check digits of every number used were
computed from the brief's rules (`0306406152` / `9780306406157`, `316148410X` / `9783161484100`, `080442957X` /
`9780804429573`, `9791000000008`).

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py isbn-lib --check` scores `.rig-check/isbn-lib/` with
`score.py`: the reference (standard library) passes 9/9 and 6/6; the broken product (it reads only an upper-case X as
ten and turns a 979 number into an ISBN-10) fails exactly the 979 hidden test and the lower-case x quality test; an
empty product fails every test with "rig could not import the package isbn". Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
