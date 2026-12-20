# notes-api-js, 2026-12-20

run-e90373a0, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, started on 4bd3b538. **Mixed** (LF.2310-2312 deployed
into it). Finished about 09:00 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | delivered with cuts | all present | none |

## What worked

The product meets every hidden and quality test. When a work order broke saving, the best attempt (13 of 13) was
put back.

## What did not

- The work order saved the store before adding the new record. Its failing unit test and the two failing criteria
  were merged into one defect, and every rewrite was of a test file (fixed: LF.2313).
- The locked suite caught 6 of 12 conclusive deliberate changes (8 with the unit tests). The misses were mostly
  internal flags in the request reader.
- The release lists 25 gaps, most of them points the suite review left open when it locked the suite.

## Added value

A working notes service with start script, README and CI file.
