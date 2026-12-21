# notes-api-java, 2026-12-21

run-3d7d5a7c, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 14:58 JST, about 113 active minutes (started after the
host's stop).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 14 locked tests pass; the locked suite noticed 10 of 12 conclusive deliberate
changes (0.83).

## What did not

- Verdict "delivered with cuts": the sprint was re-planned once and escalated; several major code-review findings (the
  controller, the exception handler and the product's own tests) had one fix pass and were not reviewed again, and one fix
  was reverted. Six defects were left open against a five-run mean of three.
- Locked browser tests are weak or over-tight: one passes with nothing asserted on a machine with no non-loopback address,
  another pins the note's keys to exactly three.
- The suite missed `==` made `!=` at `GlobalExceptionHandler.java` line 99.

## Added value

A working Java notes service with a start script, persistence and a README.
