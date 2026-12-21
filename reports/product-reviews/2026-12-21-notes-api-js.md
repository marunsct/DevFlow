# notes-api-js, 2026-12-21

run-e8f484ef, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 15:12 JST, about 116 active minutes (started after the
host's stop).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 10 locked tests pass; verdict delivered.

## What did not

- The locked suite noticed 5 of 12 conclusive deliberate changes (0.42; 0.75 with the unit tests), below the usual level for
  this family.
- Two fixes were reverted (a five-run mean of none).
- Locked tests ask less than the criteria: no test sees an empty list, none checks the service binds 127.0.0.1, the
  malformed-id case covers only `abc`, and the create test never reads the note back.

## Added value

A working Node notes service with start script, persistence and README.
