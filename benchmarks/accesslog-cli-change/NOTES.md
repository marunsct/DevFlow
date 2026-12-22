# accesslog-cli-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the accesslog-cli reference, `.rig-check/accesslog-cli/reference`, copied unchanged) and a change brief. Held out
since 2026-12-22 (`held_out_since`), as its base family is: Measure runs only, never a source of fixes.

**What it probes.** Whether the harness changes a working Python command it did not write without breaking it: a new
key in the existing JSON (`methods`, counted per method as written in the line), a new field on each entry of an
existing list (`top_paths[].bytes`, with `-` as 0 and the query string still cut off) while the ranking and `--top`
stay, and a new option that filters the whole summary (`--status <code>`: requests, bytes, statuses, methods and top
paths count only that code, other well-formed lines are neither requests nor skipped, broken lines still skipped) for
the JSON and the readable summary alike, refusing a code that is not three digits like a bad `--top`, while every log
that works today gives the same summary and every refusal stays.

**Left open on purpose:** the readable summary's layout (methods and bytes may be shown), the wording of the error
message, how `--status` is refused (an argument parser's own usage error counts, as for `--top`).

**Tests.** `hidden/` is accesslog-cli's nine hidden tests and its `conftest.py`, unchanged, plus `test_the_change.py`
(five tests written from `brief.md` alone). `quality/` is accesslog-cli's quality set, unchanged. accesslog-cli's
capability set is not part of this rig.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/accesslog-cli-change <out>`:
- `base/`: 9 of 14 hidden (every old test, no new one), quality 4 of 4.
- `reference/` (base + the change, standard library): 14 of 14 hidden, quality 4 of 4.
