# pantry-api, 2026-12-21

run-1bf7abd7, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 17:08 JST, about 124 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 10 locked tests pass.

## What did not

- Verdict "delivered with cuts": eight defects were left open against a five-run mean of 0.4, and one unit test was set
  aside because it failed in 2 measurements while the acceptance suite passed in full.
- The locked suite noticed 5 of 12 conclusive deliberate changes (0.42; 0.92 with the unit tests).
- The suite and the specification number their criteria differently (AC-1 to AC-8 against AC-1 to AC-13), so the ids on
  tests name different criteria in the two documents. A restart test uses a handle the specification rules out, and the
  trimming rule for equal item names is untested.
- Tool failures, redundant reads (8.5% against none) and identical calls ran above their means.

## Added value

A working kitchen-stock service with README; its tests lean on the unit suite more than on the locked one.
