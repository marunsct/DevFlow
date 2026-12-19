# expenses-api, 2026-12-19

run-95465327, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (later deploys). Completed
23:50 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 6/6 | delivered | 0.875 | none |

## What did not

- The locked suite caught only 2 of 12 deliberate changes (5 with the unit tests), against a 5-run mean of 0.45.
  The survivors are mostly `or`/`and` swaps in the error-answer code and `db.py`.
- The README says how to start the service and not how to test it (the only run of 124 in three days).
- The technical lead re-read the same files several times (identical calls 0.07 against a mean of 0.02).

## Added value

A working household expenses service that meets the brief, with totals per category and data kept over a restart.
