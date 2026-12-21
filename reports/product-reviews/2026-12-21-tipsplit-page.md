# tipsplit-page, 2026-12-21

run-6799edad, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 20:41 JST, about 127 active minutes. The second run of this
family today; the first scored 9/9, 5/5 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes, all 10 locked tests pass and the locked suite noticed 11 of 12 conclusive deliberate
changes (0.92; all with the unit tests), the strongest suite of the day.

## What did not

- Verdict "delivered with known defects". Tool failures (6.3% against 1.2%) and identical calls ran above their means.
- Locked tests ask less than the criteria: every invalid case checks only that a message is non-blank, nothing shows a valid
  entry clears a shown message, the two-decimal check runs on one input, and a test of the mobile width passes before
  anything is built.

## Added value

A working tip-splitting page, no server needed, with README.
