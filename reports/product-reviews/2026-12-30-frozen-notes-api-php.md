# notes-api-php (ARM 234), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 03:38
to 06:25 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-php, run-e5ed0be4 | A, C | 9/9 | 8/8 | 9/9 | 0.917 (0.917), 12 of 12 conclusive | 1.0 | delivered | 167 min |

The previous run of this family (12-29, arms A C D) was 9/9 8/8 9/9, delivered, mutation 0.5 (0.667), in 324 min.

## What happened

- Every hidden, quality and capability test passes, and the verdict "delivered" is honest.
- The architect stage ran from 03:38 until some time between 04:19 and 04:34 JST, the audits that bracket it. The design
  review settled two major specification contradictions: how the handlers receive their store, and the order of the
  JSON 404/405 middleware (DR-16, DR-18).
- Arm A offered nothing before the lock: the suite already scored 1.0 over 10 conclusive changes. The scorer's pass
  reads 0.917.
- Eight review notes were open at the lock. Among them:
  - refusals are checked by status code only;
  - the whitespace cases are two members of one kind;
  - nothing checks that the service binds to 127.0.0.1;
  - nothing checks a 204 carries no Content-Type.

  The hidden sets pass on all of them.
- The scorer flags five regressions: the identical-call rate (0.076 against 0.018), one reply lost to length (4% of
  output), 2 reverted fixes, and 13 defects left open against a mean of 2.2. That is a lot of fixing churn for a
  product that delivered clean.
