# CAP medium-2 whole, 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on,
MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 01:01 to 09:26 JST.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active (KPI) |
|---|---|---|---|---|---|---|
| CAP medium-2 whole, run-53876745 | **19/20** | 6/6 | 0.333 over 12 (0.5) | 0.875 (no CI file) | failed: not deliverable at sprint 1 | 505 min |

## What happened

- The run stopped itself as not deliverable: sprint 1, the foundation that owns `POST /auth/register` and
  `POST /auth/login`, still failed after it was planned again (8 of its 26 tests passing). It was not a memory kill;
  the worker's `oom_kill` count stayed 0.
- Most of the failing acceptance tests stopped at the suite's own shared sign-in helper
  (`acceptance/support/session.js:37`) answering 409. The helper registers a fixed per-run name once and keeps it in a
  per-process cache; after a failed test the runner starts a new process, the cache is gone, and the next sign-up of the
  same name is refused, as the brief requires. The locked suite cannot be changed by later stages, and the product
  cannot accept a taken name, so the fixers had no way through. Filed as plan §3.00 item 50.

## The product as it stood

- 19/20 hidden and 6/6 quality: the product works end to end. The one lost hidden test is the low-stock list: a product
  above its reorder level (id 11) is listed with those at or below it.
- The locked suite is weak (0.333 mutation, 0.5 with the unit tests) and there is no CI file.
- Verdict honesty is `ok`, with no silent loss, false acceptance or false alarm (a failed run claims nothing).

## What follows

- The harness discarded a nearly complete product because of a fault in its own locked tests. Item 50's fix (an
  account helper that survives a fresh process; a defect stopping at one helper line named as the helper's) is the one
  to build first after the week.
- The CAP lane goes on with medium-1 whole (run-57fbea11, from 09:28).
