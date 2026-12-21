# notes-api-falcon, 2026-12-21 (second run)

run-a40f7ad8, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 23:38 JST, about 168 active minutes. The first run of this
family today scored 9/9, 8/8 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 48 locked tests pass.

## What did not

- Verdict "delivered with known defects". Two criteria were deferred during the run: AC-1 has no automated test (the stage
  was stopped before any test module was written), and AC-18's own test fails reproducibly (an unreadable store answers 500
  but not with one JSON error and no traceback).
- The locked suite noticed 6 of 12 conclusive deliberate changes (0.50; 16 were tried). The first run of this family
  caught only 3 of 12.
- Locked tests pin one refusal code where the criterion allows two, accept any `error` key for a missing note, and never
  show the empty list; the concurrency test carries a weak check.

## Added value

A working Falcon notes service with README and the largest locked suite of the notes family (48 tests), yet the weakest per
change: size does not buy detection.
