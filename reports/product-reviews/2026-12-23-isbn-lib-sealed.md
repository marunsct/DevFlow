# isbn-lib, 2026-12-23 (shakedown, sealed)

run-63842b88, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on.
Started 04:20 JST, finished about 05:45 JST, wall about 85 minutes. Mixed versions (the 04:48 deploy of LF.2365).

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 9/9 | 6/6 | 7/7 | 1.0 (12 of 12) | all present | none |

## What worked

- A perfect product with a suite that notices every change, and an honest "delivered".
- Arm A checked the suite before its last lock and found nothing to add (1.0 already, 5.5 seconds). D and E fired.

## What did not

- Two locked tests on spacing and case forms of an ISBN were reclassified under dispute.
- Tool failures were at 6.2% against a 5-run mean of 2.9%.
- **Arm A read as fired although it added nothing.** Fixed as LF.2366: fired now means a test was kept. Without the
  fix, runs where the step only checked the suite would have counted as the arm acting.

## Added value

A clean library run. Its no-op strengthening is what exposed LF.2366 before the frozen week relied on the count.
