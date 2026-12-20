# notes-api-rust, 2026-12-21

run-9b0f5bb2, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (a deploy into it). Finished 03:46 JST,
about 132 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes; the locked suite noticed 10 of 12 deliberate changes.

## What did not

- Six defects were left open and two fixes reverted, both above the usual.
- One unit test was set aside after failing while the locked suite passed.
- The suite was locked with gaps: unusable ids on update and delete, and "nothing was stored" judged only by the
  list's length.

## Added value

A working notes service in Rust with a start script, a README and a CI file.
