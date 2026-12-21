# notes-api-go, 2026-12-21

run-c14d8292, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:15 JST, about 81 active minutes (host off 383
minutes in the middle; LF.2324).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and the 18 locked tests pass; verdict delivered.

## What did not

- The locked suite noticed 7 of 12 conclusive deliberate changes (score 0.58), the weakest of the batch after
  notes-api-falcon.
- Locked tests pin more than the brief says: one fixes the refusal to exactly 400 and an error body no brief names, another
  an exact 404/405 body. A correct product answering 422 would fail them.
- Two tests carry acceptance ids that do not match what they prove.

## Added value

A working Go notes service with start script, persistence and README.
