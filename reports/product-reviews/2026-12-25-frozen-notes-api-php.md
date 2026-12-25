# notes-api-php (ARM 102), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arms A, D and E on, C off, LF.2338 on. Ran
beside five or six other runs (11:53-13:23 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-38fa4f97 | 9/9 | 8/8 | 0.5 (0.5) | 1.0 (suite 18 passed / 0 failed) | 89 min |

## What happened

- **A clean delivery:** full hidden marks, every edge held, verdict honest, handoff 1.0, no visible-hidden gap.
- **Arm A raised the suite's own mutation reading 0.7 -> 0.9:** 15 stronger tests offered, 4 kept, 11 refused because
  they noticed no change and 1 because it changed the product (10 conclusive changes of 10 tried). **The scorer reads
  0.5**, not 0.9: the same gap as the signups-api run this morning (arm A's own reading above the scorer's), another
  case for plan 3.00 item 24.
- **Arm D** checked its one unit test file at writing; nothing was sent back.
