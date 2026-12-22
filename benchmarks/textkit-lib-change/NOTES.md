# textkit-lib-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the textkit-lib reference, `textkit-lib/reference`, copied unchanged) and a change brief.

**What it probes.** Whether the harness changes a working Python library it did not write without breaking it: a new
keyword on an existing function (`slugify(text, separator=...)`, the default answer unchanged, an empty separator
allowed), a new function that reuses the library's own idea of a word (`initials`, words as `word_count` counts them)
and a new function with a rounding rule, a zero case and a refusal (`reading_time`: whole minutes rounded up, 0 for no
words, a ValueError for a speed below 1), while every existing call answers and refuses as it did.

**Tests.** `hidden/` is textkit-lib's eight hidden tests, unchanged, plus `test_the_change.py` (five tests written
from `brief.md` alone). `quality/` is textkit-lib's quality set, unchanged. textkit-lib's capability set is not part
of this rig.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/textkit-lib-change <out>`:
- `base/`: 8 of 13 hidden (every old test, no new one), quality 7 of 7.
- `reference/` (base + the change, standard library): 13 of 13 hidden, quality 7 of 7.
