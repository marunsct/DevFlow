# notes-api-ruby, 2026-12-21

run-baab1525, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 17:50 JST, about 114 active minutes (6 of 121 minutes
were the deploy's pause, taken off).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 13 locked tests pass; the first run scored with LF.2323 and LF.2324 deployed
reads its active minutes correctly.

## What did not

- Verdict "delivered with known defects". The locked suite noticed 6 of 12 conclusive deliberate changes (0.50; 0.83 with the
  unit tests), below the family's five-run mean of 0.71.
- Locked tests ask less than the criteria: no test restarts the service, the data-folder check passes with any file in it,
  the 404 body and the 204's empty body are not checked, ids are not shown to start at 1, and only two kinds of invalid
  title are tried.

## Added value

A working Ruby notes service with start script, persistence and README.
