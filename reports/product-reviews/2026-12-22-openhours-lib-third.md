# openhours-lib, 2026-12-22 (third run)

run-e5330b28, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 17:28 JST, 66 active minutes (wall 68). Paused
for the 16:41 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Verdict "delivered", 10/10 hidden, in 68 minutes. With the unit tests included,
11 of 12 deliberate changes were caught (0.92).

## What did not

- Two locked tests (hand-typed variants, unmentioned days) were reclassified under dispute, and two fixes were reverted.
- The design review left open a contradiction on what an opening period is. Ten lines of the interface contract (the
  parse examples) were not checked at release.

## Added value

A fast, clean library delivery.
