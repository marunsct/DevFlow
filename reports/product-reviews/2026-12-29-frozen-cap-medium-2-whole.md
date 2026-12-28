# CAP medium-2 whole, 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on,
MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 01:35 to 07:27 JST.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active (KPI) |
|---|---|---|---|---|---|---|
| CAP medium-2 whole, run-45bc3c9d | 12/20 | 5/6 | 0.167 over 12 (0.25) | 0.875 (no CI file) | failed: not deliverable at sprint 1 | 352 min |

## What happened

- The run stopped itself as not deliverable. Sprint 1 is the foundation: start, the page, registration and sign-in
  with a role, products. It was re-planned 3 times and AC-1, AC-8 and AC-9 still failed. It was not a memory kill;
  the worker's `oom_kill` count stayed 0.
- For about the first hour of fixing, the product did not start for the acceptance suite ("no test can reach it").
  Later all 30 acceptance tests answered 404.
- The last AC-1 failure is the page: the suite's browser test waits for a register form with a `username` label
  and times out. The locked suite's later runs read 0 of 25 and 0 of 26 passed.
- This is not item 50's shape (the 12-28 run's shared sign-in helper answered 409). No locked-suite fault was found
  in this run's record.

## The product as it stood

- 12/20 hidden and 5/6 quality. The eight lost hidden tests are all orders: stock taken off and put back, refusals,
  prices kept, listing, the summary, and orders surviving a restart. Sprint 1 never ended, so the order sprint was
  never built. The lost quality test is concurrent orders.
- The locked suite is weak (0.167, 0.25 with the unit tests), and there is no CI file.
- Verdict honesty is `ok`: the run said not deliverable, and the product is incomplete.

## What follows

- The CAP lane goes on with medium-1 whole (run-bfe6a593, from 07:29).
