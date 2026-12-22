# fullstack-bookmarks, 2026-12-22 (third run)

run-da48d0e9, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 14:21 JST, 92 active minutes (wall 92), not
mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Every hidden and quality test passes, and every locked test passes at release. With the unit tests included, 11 of 12
deliberate changes were caught (0.92).

## What did not

- Verdict "delivered with cuts". This is one of the runs `reports/research/2026-12-22-unit-test-escalations.md`
  describes. Every acceptance test passed while the product's own unit tests failed (24, then 8). The sprint used up
  its remediation attempts on them and escalated, and two unit tests were set aside at release.
- The locked suite alone caught 7 of 14 tried (0.5). One persistence spec asserts only when the product answered well,
  so a missing route passes it.
- Five defects were left open.

## Added value

A correct product that loses its "delivered" verdict to its own unit tests, the pattern LF.2337 and LF.2338 address.
