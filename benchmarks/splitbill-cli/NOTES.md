# splitbill-cli: what it is for

First contact, held out since 2026-12-17 (`first_contact` in `bench.json`): Measure runs only (`MEASURE=1 loop.sh bench
splitbill-cli`), run once in a qualification batch and never a source of fixes while it is in the first-contact pool.
One of ten briefs written for Q6 of the launch-readiness review (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`,
C5), in a domain no other family shares. The pool's Node.js command.

**What it probes.** Whether the harness builds an `npm link`-installable Node.js command from a custom line format: a
`people:` header, payments shared by everyone or, after `|`, only by those named (the payer included or not), comments
and empty lines skipped, balances as paid minus share rounded to cents with everyone listed (0 included), numbers in a
payment's words never read as its amount, and refusals that name the line (an unknown payer or sharer, an amount that
is not a number above 0) or not (no people line, a missing file), with no stack trace.

**Spelled out by the brief** (so the rig reads them as written): `split <file>` installed with `npm link`, `--json`
with `{"balances": {name: amount}}`, the file format with an example and its balances, line numbers counted from 1.

**Left open on purpose:** the readable report's layout and how it shows a sign (a minus or words such as "owes"), the
error messages' wording beyond the line number (`line 3`, `Line #3:`, `trip.txt:3`), how the program is declared
(`bin` as a string or an object), JSON numbers as numbers or numeric text.

**How the tests run the product** (`hidden/conftest.py`, the same file in `quality/`): what `npm link` would install -
the `split` entry of `package.json`'s `bin` (or its only entry), else a usual entry file - run with `node` in a folder
of its own (declared packages installed first when none are shipped). The readable report is held to every name on a
line with its balance's amount. A product with no entry file fails every test with "rig could not find the program".

**Rig check (2026-12-17):** `python scripts/bench/rig_check.py splitbill-cli --check` scores
`.rig-check/splitbill-cli/` with `score.py`: the reference (no npm packages) passes 10/10 and 4/4; the broken product
(the payer always takes a share; amounts below 0 accepted) fails exactly the hidden test of a list without the payer
and the quality test of amounts of zero or below; an empty product fails every test. Recorded in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`.
