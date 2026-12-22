# league-api, 2026-12-22 (third run)

run-3e2169d0, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Finished 22:01 JST, wall 131 minutes.
Mixed versions (the evening deploys).

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 6/6 | 8/8 | all present | none |

## What worked

Verdict "delivered". One of the first two runs scored on the new capability set (LF.2351): it holds all 8 added
rules of the brief. Three defects were raised and none reverted.

## What did not

- The locked suite caught only 6 of 12 deliberate changes (0.50).
- One locked test, on the table's ordering, was reclassified under dispute.
- One write line of the interface contract was not sent 16 creates at once.

## Added value

A correct product that also holds the stricter new tests; its suite would miss half of the regressions.
