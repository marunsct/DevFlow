# numerals-lib-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the numerals-lib reference, `.rig-check/numerals-lib/reference`, copied unchanged) and a change brief. Held out since
2026-12-22 (`held_out_since`), as its base family is: Measure runs only, never a source of fixes.

**What it probes.** Whether the harness changes a working Python library it did not write without breaking it: a new
keyword on an existing function (`to_roman(n, lower=True)`, every refusal unchanged with it), a new function that must
never raise and answers a real bool (`is_roman`, for text and for anything else) and a new function built on the two
existing ones (`add_roman`, any case in, capitals out, a ValueError for a bad numeral or a sum past 3999), while every
existing call answers and refuses as it did.

**Tests.** `hidden/` is numerals-lib's eight hidden tests and its `conftest.py`, unchanged, plus `test_the_change.py`
(five tests written from `brief.md` alone). `quality/` is numerals-lib's quality set, unchanged. numerals-lib's
capability set is not part of this rig.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/numerals-lib-change <out>`:
- `base/`: 8 of 13 hidden (every old test, no new one), quality 6 of 6.
- `reference/` (base + the change, standard library): 13 of 13 hidden, quality 6 of 6.
