# league-api, 2026-12-21 (second run)

run-24eda624, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 21:21 JST, about 182 active minutes. The first run of this
family today scored 9/9, 6/6 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 23 locked tests pass.

## What did not

- **Twenty-two of the product's own unit tests were set aside**, not raised as defects, because each failed in two measurements
  while the locked acceptance suite passed in full: a large share of the unit suite the run wrote does not hold on a repeat.
  The verdict is "delivered with cuts", four defects were left open (mean 1.4) and one fix was reverted.
- The locked suite noticed 6 of 12 conclusive deliberate changes (0.50; 0.75 with the unit tests), and the tolerance rule
  ("Red Lions" and "red lions" are the same team) is not told apart by any locked test.
- Design review left open contradictions on how the data file is written atomically and renamed aside when unreadable.

## Added value

A working five-a-side league table service with README; the unit suite, not the product, is what is unstable.
