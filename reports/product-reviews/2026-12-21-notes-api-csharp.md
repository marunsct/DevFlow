# notes-api-csharp, 2026-12-21

run-dbb08eb9, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished 03:14 JST,
about 100 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | 7 of 8: the README names no setting | none |

## What worked

Every hidden and quality test passes, and the locked suite noticed all 7 conclusive deliberate changes.

## What did not

- The README names none of `PORT`, `DATA_DIR` or `HOST`: each description in the specification was too long to make
  into a table cell, so every row was left out; fixed (LF.2322).
- The suite was locked with gaps (nothing-stored after a refusal, the empty list, the health criterion).

## Added value

A working notes service in C# with a start script, a container file and a CI file.
