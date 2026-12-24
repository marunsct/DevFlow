# shortlinks-api (ARM 62), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(06:00-10:30 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| shortlinks-api, run-5b1f7976 | A, E | 8/8 | 4/4 | 7/7 | 0.417 (0.667) | 270 min |

## What worked

- Every hidden, quality and capability test passed.
- Arm A offered 4 tests before the last lock and kept all 4; on its own measure the suite went from 0.3 to 1.0 of 10
  conclusive changes. The scorer's own read at the end is lower (0.417).

## What did not

- **The run failed on its budget**, the week's third such case with a correct product: the technical lead stopped it
  at 269 active minutes against 240 for a green brief, so no new work was started. On the paced clock built today
  (LF.2371, not deployed), 62 of those minutes were waiting on the model: 207 paced, inside green.
- Its second pass was long: 12 defect-fix stages, 2 defects fixed, 8 left open, one fix reverted; 44 minutes went on
  schema-conformance fixes.
- Handoff 0.75: stopped before release, it has no CI file and ships data.

## Added value

A correct service that ended "failed" because the server was shared. Plan item 20's third case.
