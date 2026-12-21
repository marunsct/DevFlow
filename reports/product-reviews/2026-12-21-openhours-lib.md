# openhours-lib, 2026-12-21

run-4dbee7bc, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 16:47 JST, about 88 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes, all 81 locked tests pass and the locked suite noticed 10 of 12 conclusive deliberate
changes (0.83; all 12 with the unit tests); verdict delivered.

## What did not

- Locked tests ask less than the criteria: the midnight-edge tests accept `None`, no Sunday posted with hours is probed,
  only one of the three kinds of nonsense week is tried, and a holiday list given as a tuple, set or generator is not tried.
- Tool failures, identical calls and redundant reads ran above their means, and the prefill to decode ratio was 5.2
  against 3.4.

## Added value

A working opening-hours library with 81 locked tests, the shortest of the three runs finished in this batch.
