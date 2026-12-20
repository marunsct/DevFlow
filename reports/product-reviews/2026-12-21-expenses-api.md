# expenses-api, 2026-12-21

run-38f720dc, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished 03:02 JST,
about 162 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes.

## What did not

- A major review finding was still open at release: the README has no install section (the handoff check counts it
  as complete).
- Five of the product's own unit tests were set aside after failing while the locked suite passed.
- The locked suite noticed only 5 of 12 deliberate changes (7 of 12 with the unit tests).
- The design review left two major points open about the acceptance test cases.

## Added value

A working expenses service with a start script and a CI file.
