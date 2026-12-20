# signups-api, 2026-12-21

run-4c48eaa0, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it; paused 12 h while the
GPUs were in other use). Finished 00:14 JST, about 113 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | 7 of 8: a database file shipped | none |

## What worked

Every hidden and quality test passes; with the unit tests, 11 of 12 deliberate changes were noticed.

## What did not

- `workshops.db`, left by a test run, shipped and was committed. The release kept it because a file plan entry
  named the constant `"workshops.db"`; fixed (LF.2319).
- The locked suite alone noticed only half of the deliberate changes.
- One review stage re-read its earlier summary six times; the repeat guard answered each time.

## Added value

A working sign-up and waiting-list service with a start script, a README and a CI file.
