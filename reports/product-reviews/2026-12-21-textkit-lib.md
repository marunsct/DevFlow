# textkit-lib, 2026-12-21

run-dc598c4a, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished 04:29 JST,
about 72 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Every hidden and quality test passes, and the locked suite noticed all 6 conclusive deliberate changes.

## What did not

- AC-8 (truncation) is listed as deferred and unproven, although the hidden tests for the brief pass: two locked
  truncation cases were reclassified under dispute.
- Seven defects were left open, far above the usual.
- The suite was locked with findings the writers did not change.

## Added value

A working text library with a README and a CI file.
