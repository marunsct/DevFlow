# numerals-lib, 2026-12-20

run-a4ad40a5, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, started on 4bd3b538. **Mixed** (LF.2310-2312 deployed
into it). Finished 08:11 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 8/8 | 6/6 | delivered with known defects | readme, start, test, CI: all present | none |

## What worked

The locked suite (64 tests) passed and caught all 9 conclusive deliberate changes. The milestone review found that the
README's test command and its fallback claim were wrong, and the next work order corrected both. The documented
commands now run.

## What did not

- The specification chose `testpaths = ["test_numerals.py"]` while the tests were written under `tests/`. A bare
  `pytest` still runs everything, after a warning.
- The release still reports the README finding as open, though the work order it led to fixed it: no later review
  reads the file again. The verdict is more cautious than the product warrants.

## Added value

A working numeral library that meets the brief.
