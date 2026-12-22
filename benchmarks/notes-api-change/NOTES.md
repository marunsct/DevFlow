# notes-api-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the notes-api reference, `benchmarks/notes-api/reference`, copied unchanged) and a change brief. notes-api is not held
out, so neither is this rig.

**What it probes.** Whether the harness changes a small working Python service it did not write without breaking it:
a new field on every note (`tags`, `[]` when none are given, kept in the order given), an update that replaces the tags
when it sends them and keeps them when it leaves them out (an old client's request still works the same), a refusal
of tags that are not a list of non-empty strings that stores and changes nothing, and two query filters on the
existing list route (`?tag=` matching a whole tag only, `?q=` searching title and body without regard to capitals),
while every route, answer and refusal of the base stays as it was. Data written before the change (notes without
`tags`) must read as `"tags": []`; the reference does this, the hidden set does not test it.

**Tests.** `hidden/` is notes-api's nine hidden tests and its `conftest.py`, unchanged, plus `test_the_change.py`
(five tests written from `brief.md` alone). `quality/` is notes-api's quality set, unchanged.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/notes-api-change <out>`:
- `base/`: 9 of 14 hidden (every old test, no new one), quality 8 of 8.
- `reference/` (base + the change, standard library only): 14 of 14 hidden, quality 8 of 8.
