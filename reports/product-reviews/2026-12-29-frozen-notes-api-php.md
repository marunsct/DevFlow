# notes-api-php (ARM 281), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 01:24 to 06:48 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-php, run-3623123f | A, C, D | 9/9 | 8/8 | 9/9 | 0.5 (0.667) | 1.0 | delivered | 324 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. The verdict is plain "delivered".
- Arm A (LF.2347) offered 7 tests and kept 1; 6 were refused for noticing no change. The run's locked suite moved
  from 0.5 to 0.6. The run was in its strengthening stages (`strengthen_locked_suite_2` and `_3`) at every check
  from 05:52 to 06:37 JST.
- Arm D (LF.2349) checked 8 test files as they were written. 1 was sent back and fixed at writing.
- The scorer's mutation score is 0.5 with the locked suite alone and 0.667 with the unit tests. The run's own check
  found two changes in `src/Service.php` (lines 55 and 278) that no test noticed.
- One locked test was reclassified under dispute (AC-4/AC-11, a PUT whose title is not a string).

## Filed

Nothing new. Arm A's cost here, about 45 minutes of strengthening for one kept test, goes to the arm reading.
