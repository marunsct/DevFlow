# expenses-api, 2026-12-22 (second run)

run-ee66ba14, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 11:42 JST, 164 active minutes (wall 173). Paused
once for the 11:03 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, and seven of nine defects were closed.

## What did not

- The locked suite caught only 3 of 12 deliberate changes (0.25). With the unit tests included, it caught 10 of 12
  (0.83). Its own lock notes name the gaps: three totals tests compute the expected sum from the product's own answers,
  no test reads the whole totals list after a change, and the refusal test demands wording the brief does not fix.
- Adopted advice was not built: PATCH refuses unknown keys, while the specification says to ignore them. No decision
  records the change.
- Two fixes were reverted (five-run mean 0.2), and the redundant read rate was 0.097 (mean 0.011).

## Added value

A correct product. The weakness is a locked suite that checks totals against the product's own figures, so it would
not catch a consistent arithmetic error.
