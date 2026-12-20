# openhours-lib, 2026-12-20

run-c7d57742, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, started on ff46f5ef. **Mixed** (LF.2315 deployed into
it). Finished 10:48 JST, about 90 minutes after it started.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 5/5 | delivered | all present | none |

## What worked

The product meets every hidden and quality test, and the locked suite (77 tests) caught 10 of 12 conclusive
deliberate changes (11 with the unit tests).

## What did not

- The release lists 19 gaps, most of them points the suite review left open when it locked the suite.
- One suite-review file was read twice in a stage (a small number of reads, so the repeat rate looks high).

## Added value

A working opening-hours library that meets the brief.
