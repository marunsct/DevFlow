# notes-api-stale-knowledge (ARM 210), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 02:25
to 06:11 JST. The memory guard paused it from 03:23 to 03:34 JST (11.7 min, not counted as active).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-db614804 | C, E | 9/9 | 9/9 | 9/9 | 0.417 (0.833), 12 of 12 conclusive | 1.0 | delivered with cuts | 214 min |

The previous run of this family (12-29, arm D) was 9/9 9/9 9/9, delivered, mutation 0.667 (0.75), in 231 min.

## What happened

- Every hidden, quality and capability test passes, and the verdict is honest.
- **The gap the record names is the unit tests.** Twelve unit tests in `NoteControllerTest` were set aside, not raised as defects:
  each failed in two measurements of the product while the locked suite passed in full. LF.2338 rewrote one failing
  unit test file beside the green suite and kept it, but the rest stayed red.
- The locked suite was weak on mutation, 0.417 against a 5-run mean of 0.8. With arm A off, nothing strengthened it
  before the lock. Eleven review notes were open at the lock. Among them:
  - no test that a refused PUT stores nothing;
  - no test that ids are not reused after a restart;
  - whitespace titles tried only with spaces;
  - a data-directory test any non-empty file passes.

  The hidden sets pass on all of them.
- The guard pause cost no score: the run was resumed and finished.
- The scorer flags four regressions: mutation, redundant reads, identical calls, and 3 defects left open against a
  mean of 1.
