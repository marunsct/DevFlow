# notes-api-ruby, 2026-12-20

run-7443dc3b, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished about 11:27 JST.
Scored again after the scorer's fixtures were fixed (LF.2317).

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 (first scoring: 6/8) | delivered with known defects | all present | none |

## What worked

The product meets every hidden and quality test, and the locked suite caught 11 of 12 conclusive deliberate changes.

## What did not

- The first scoring lost two cases to the scorer: its fixture never read the service's output, and the service
  blocked once it had logged enough.
- A unit test that deadlocked cost the testing stage about half an hour (fixed: LF.2315).

## Added value

A working notes service in Ruby with a start script, a README and a CI file.
