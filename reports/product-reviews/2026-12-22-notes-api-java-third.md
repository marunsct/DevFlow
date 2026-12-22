# notes-api-java, 2026-12-22 (third run)

run-809e9209, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 17:08 JST, 147 active minutes (wall 153). Paused
for the 16:41 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, and the locked suite caught 10 of 12 deliberate changes
(0.83), one of today's strongest notes-api suites.

## What did not

- Six defects were left open, and one fix was reverted. One locked test on restart data was reclassified under dispute.
- Four lines of the interface contract were not checked at release, including ids that are not plain integers.
- The run took 153 minutes, among the longest today.

## Added value

A correct Java service with a strong suite, but slow, and with open defects the verdict does not count against it.
