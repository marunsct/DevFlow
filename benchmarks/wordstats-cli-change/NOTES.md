# wordstats-cli-change: what it is for

A change-request rig (combined plan 2026-12-22, item 6), built like `tasks-api-change`: the run starts from `base/`
(the wordstats-cli reference, `wordstats-cli/reference`, copied unchanged) and a change brief.

**What it probes.** Whether the harness changes a working command-line program it did not write without breaking it:
a new option that replaces the default output (`--unique`, plain and `--json`, words compared in lower case as
`--top` already compares them), a new option that narrows an existing one (`--min-length`, applied before the top list
is cut), and a new refusal on an existing option (`--top` below 1: standard error, nothing on standard output, status
2, as the missing-file error already does), while the three counts, `--top`, `--json`, standard input and the
missing-file error print and exit as they did.

**Tests.** `hidden/` is wordstats-cli's eight hidden tests, unchanged, plus `test_the_change.py` (five tests written
from `brief.md` alone). `quality/` is wordstats-cli's quality set, unchanged. wordstats-cli's capability set is not
part of this rig.

**Proof both ways (2026-12-22),** `python scripts/bench/score.py <product> benchmarks/wordstats-cli-change <out>`:
- `base/`: 8 of 13 hidden (every old test, no new one), quality 6 of 6.
- `reference/` (base + the change, standard library): 13 of 13 hidden, quality 6 of 6.
