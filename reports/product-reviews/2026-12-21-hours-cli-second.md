# hours-cli, 2026-12-21 (second run)

run-b0504924, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 23:00 JST, about 101 active minutes. The first run of this
family today scored 9/9, 6/6 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 22 locked tests pass; the locked suite noticed 7 of 12 conclusive deliberate
changes (0.58; all 12 with the unit tests).

## What did not

- Verdict "delivered with known defects". The suite's own list names a test no test carries (leading zeros dropped from the
  date and times), and another test cannot pass for any product and was reclassified under dispute.
- Locked tests ask less than the criteria: no case gives `--client` a value in another letter case, the impossible-time
  fixture has both halves invalid so a product checking only one half passes, and the no-dependency test misses a dev
  dependency.
- Redundant reads (6.7% against 2.9%) ran above the mean.

## Added value

A working hours-summing command with README.
