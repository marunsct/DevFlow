# notes-api-rust (ARM 155), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 01:34
to 03:39 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-rust, run-87be2a2a | A, D, E | 9/9 | 8/8 | 9/9 | 1.0 (1.0), 12 of 12 conclusive | 1.0 | delivered | 124 min |

## What happened

- Every hidden, quality and capability test passes, the locked suite killed every conclusive mutation, and the verdict
  "delivered" is honest. This is a clean run.
- **Arm A worked as designed.** LF.2347 offered 2 tests before the last lock and kept both, raising the suite's own
  mutation score from 0.7 to 1.0 over 10 conclusive changes. The scorer's pass agrees (1.0).
- LF.2338 rewrote failing unit test files beside the green suite, kept 2 and put back 3. Arm D checked 2 test files at
  writing; none needed sending back.
- Arm E held the specification to the brief: design review settled a rate limit the specification had added, which
  the brief never names (DR-9, DR-10).
- Two notes were still open at the lock, both about persistence: no locked test restarts the service. The hidden
  restart tests pass.
- The scorer flags one regression, the tool failure rate (0.033 against a 5-run mean of 0.021).
