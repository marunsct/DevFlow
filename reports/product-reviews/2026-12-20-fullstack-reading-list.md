# fullstack-reading-list, 2026-12-20

run-49e247fb, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished about 11:15 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 5/5 | delivered with known defects | all present | none |

## What worked

The product meets every hidden and quality test, although the locked suite ended at 9 of 10.

## What did not

- One criterion shipped as unproven: its browser test read the page's count once, right after changing a status, and
  passed or failed by timing on the same product (fixed for later suites: LF.2316).
- The locked suite caught 4 of 12 conclusive deliberate changes (6 with the unit tests), below the recent average.

## Added value

A working reading list with a page, a service, a README and a CI file.
