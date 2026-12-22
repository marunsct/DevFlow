# splitbill-cli-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the splitbill-cli reference, `.rig-check/splitbill-cli/reference`, copied unchanged) and a change brief. Held out
since 2026-12-22 (`held_out_since`), as its base family is: Measure runs only, never a source of fixes.

**What it probes.** Whether the harness changes a working Node command it did not write without breaking it: an
extension of the line format (`name*N` shares in a payment's list, a bad count refused with the line number like an
unknown name), a new option with its own JSON (`--settle`: transfers from those who owe to those owed that bring every
balance to 0 to the cent in at most n-1 payments, none when all are even, and a readable form) and a new key in the
existing JSON (`total`), while every file that works today gives the same balances and every refusal stays.

**Left open on purpose:** which settling transfers are chosen (the tests apply them and check the result), the
readable `--settle` layout beyond both names and the amount on a line.

**Tests.** `hidden/` is splitbill-cli's ten hidden tests and its `conftest.py`, unchanged, plus `test_the_change.py`
(five tests written from `brief.md` alone). `quality/` is splitbill-cli's quality set, unchanged.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/splitbill-cli-change <out>`:
- `base/`: 10 of 15 hidden (every old test, no new one), quality 4 of 4.
- `reference/` (base + the change, no npm packages): 15 of 15 hidden, quality 4 of 4.
