# accesslog-cli, 2026-12-21

run-30be9364, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 18:27 JST, about 70 active minutes (the deploy's pause
taken off). The second run of this family today, the shortest of the batch.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes, all 19 locked tests pass and the locked suite noticed 10 of 12 conclusive deliberate
changes (0.83; all 12 with the unit tests); verdict delivered.

## What did not

- Locked tests pin more than the criteria say: two assert the whole text output byte for byte, wording, headers and
  indentation included, and one a hand-picked 120-character ceiling for every bad value; the JSON key order and the default
  `--top` in human mode are not shown.
- Redundant reads (6.8% against 2.0%) ran above the mean.

## Added value

A working access-log summary command with README.
