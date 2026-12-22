# hours-cli, 2026-12-22 (third run)

run-ecd99276, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 11:14 JST, 74 active minutes (wall 84). Paused once
for the 11:03 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, all 31 locked tests pass, and both defects raised were closed.
The locked suite caught 9 of 12 conclusive deliberate changes (0.75).

## What did not

- Eight weaknesses of the locked suite stayed open at lock: nothing proves the product runs as `hours <file>` after
  linking or with no extra packages, the bad-time case is tried only on the start token and only with both halves invalid,
  the month filter is tried with one malformed value, and the JSON report's key order is never checked.

## Added value

A clean command-line tool on the newest harness, with no open defects; the suite's gaps are in the install path and the
malformed-input variants rather than the arithmetic.
