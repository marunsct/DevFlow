# shortlinks-api (ARM 306), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 03:40
to 05:04 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| shortlinks-api, run-b5ae453e | A, C, D | 8/8 | 4/4 | 7/7 | 1.0 (1.0), 10 of 10 conclusive | 1.0 | delivered | 83 min |

The previous run of this family (12-29, arms A C) was also 8/8 4/4 7/7, delivered, in 283 min.

## What happened

- A clean run: every hidden, quality and capability test passes, every conclusive mutation is killed, and the
  verdict "delivered" is honest. The scorer flags no KPI regression.
- **Arm A strengthened the suite.** LF.2347 offered 10 tests before the last lock and kept 6. It refused
  4 because they noticed no change. The locked suite's own mutation score rose from 0.5 to 1.0 over 8 conclusive
  changes, and the scorer's pass agrees (1.0 over 10).
- Arm D checked 3 test files at writing: 2 were sent back and 2 fixed at writing. LF.2338 rewrote one failing unit
  test file beside the green suite and kept it.
- Four review notes were open at the lock. Among them: the visit-count test never reads the count before following,
  and the interface walk-through never takes the 409 or refusal paths. The hidden sets pass on all of them.
