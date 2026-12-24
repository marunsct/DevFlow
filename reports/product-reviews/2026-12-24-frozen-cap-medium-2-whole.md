# CAP medium-2 whole, 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. Capability lane: built whole
(`MEDIUM_BRIEF_AS_CHAINED_PARTS` off, owner decision 12-24 09:40 JST), LF.2338 on, the brief confirmed as large. Ran
beside nine queue runs (14:46-20:58 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Active | Ended |
|---|---|---|---|---|---|
| medium-2, run-cf2ff35c | 1/20 | 0/6 | 0.167 (0.167) | 373 min | stopped: sign-in still failing after the foundation sprint was planned again |

## What happened

- **The product serves the brief's routes at other paths.** The brief names `POST /auth/register`,
  `POST /auth/login`, `POST /products`, `POST /orders` and the rest. The specification mounted every router under
  `/api`, so 17 of the 20 hidden tests failed on a 404. The one pass is the web page at `/`, which needs none of the
  brief's API routes.
- **The harness saw it and let it stand.** The architecture review named the mismatch: the test steps use
  `/auth/register` and the contract uses `/api/auth/register`. It rated this Minor and advised keeping the
  contract's paths. Nothing compares the contract's paths with the brief's, so the run's own suite (22 passed / 1
  failed) was written against `/api` and never noticed. **The 12-23 medium-2 run (5/20) did the same.** That run's
  transcript names `/api/auth` 337 times. Filed as plan §3.00 item 30. It is the costliest finding of the capability
  lane so far.
- The run stopped at 20:58 JST. Sign-in (AC-8) still failed after the foundation sprint was planned once more, and
  every later sprint builds on it. That stop was right for the product as built.
- One of the harness's own checks raised 15 false defects. The long-value probe resent a body whose product code was
  already taken and read the 409 as a refused long value (item 29). It did not decide the run.
- Handoff was 0.375: no README or CI file, because release never ran.

## Against the other capability runs

medium-1 has delivered in the lane (17/17 chained-on). medium-2 has now lost twice, built whole (1/20) and chained-off
(5/20), and both losses share the moved routes. Until item 30 is built, a medium-2 run measures that gap more than the
model's capability. The lane keeps its alternation for the rest of the week, so the measurement stays comparable,
and the fix is first in line after it.
