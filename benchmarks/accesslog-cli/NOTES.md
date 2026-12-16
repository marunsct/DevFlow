# accesslog-cli: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
accesslog-cli`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool.
One of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares.

**What it probes.** Whether the harness builds a Python command that parses a fixed line format it is shown once by
example (the common log format) and aggregates over it: requests and status codes counted, a total of the size field
with `-` as 0, paths counted without their query string, the top paths ranked by count with ties in alphabetical
order and cut by `--top` (five by default), lines not in the format skipped and counted, empty lines ignored, and a
missing file or a bad `--top` answered with a short error and a failing exit, no traceback.

**Spelled out by the brief** (so the rig reads them as written): `python -m accesslog <file>`, `--top N`, `--json` and
every JSON key (`requests`, `skipped`, `bytes`, `statuses` with the codes as text, `top_paths` of `path`/`count`).

**Left open on purpose:** the readable summary's layout and wording, extra JSON keys, how the format is parsed (a
regular expression or a split), how `--top` is refused (an argument parser's own usage error counts).

**How the tests run the product** (`hidden/conftest.py`, the same file in `quality/`): `python -m accesslog` with the
scorer's interpreter, the product's folder and its `src/` on the import path, in a folder of its own. The readable
summary is held only to each top path on a line with its count and the number of requests somewhere; a refusal is a
non-zero exit, a message on the error output and no traceback. A product with no `accesslog` module fails every test
with "rig could not find the program", before any check of an exit code.

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py accesslog-cli --check` scores
`.rig-check/accesslog-cli/` with `score.py`: the reference (standard library) passes 9/9 and 4/4; the broken product
(query strings kept in the paths, ties left in the order first seen) fails exactly the query-string hidden test and the
alphabetical-ties quality test; an empty product fails every test. Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
