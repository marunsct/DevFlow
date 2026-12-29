# polls-api (ARM 217), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 21:04 to 22:43 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| polls-api, run-cf025a1c | A, D | 9/9 | 6/6 | 6/6 | 0.833 (1.0) | 1.0 | delivered | 98 min |

## What happened

- 98 active minutes, none paused. Eight defects raised, six fixed, two left open; two fixes reverted, which the scorer
  flags (5-run mean 1.2).
- Arm A (LF.2347) offered 4 strengthenings and kept all 4, lifting the locked suite from 0.9 to 1.0 on its own read
  before the last lock. Arm D checked 2 test files as written; both loaded and passed.
- Design review settled two contradictions (DR-9, DR-10) and left five open at an escalation, among them a [major]:
  the specification adds a rate limit the brief never names.

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm.
- The scorer's mutation read is 0.833 on the locked suite and 1.0 with the unit tests. Five gaps were named at lock,
  among them no test that tells half-up rounding (the specification's ADR-02) from Python's default, and a vote test
  that checks only the total, not which option got it.
- Against the morning run (A: 9/9, 6/6, 6/6, 1.0, 111 min, delivered with cuts): the same marks with a clean verdict.

## What follows

- Nothing new to file.
