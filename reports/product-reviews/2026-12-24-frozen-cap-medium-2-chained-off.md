# CAP medium-2 chained-off, 2026-12-23/24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483 throughout. Capability lane:
`MEDIUM_BRIEF_AS_CHAINED_PARTS` off, LF.2338 on, the brief confirmed as large. Ran beside nine queue runs
(19:54-00:12 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Wall | Ended |
|---|---|---|---|---|---|
| medium-2, run-a8c5b5fe | 5/20 | 1/6 | 0.167 (0.333) | 257 min | stopped: foundation sprint not built |

## What happened

The plan's first sprint was the foundation (the service starts, a staff account signs in, a manager creates, patches
and restocks a product through the real HTTP interface, the page served at `/`). After it was planned again it still
passed only 10 of its 23 acceptance tests: `POST /api/auth/refresh` answered 401, `POST /api/products` 400, and login
(AC-8) failed, which every later sprint calls. The harness stopped the run there rather than build later sprints on
a broken base (combined plan item 8), at 257 of its 480 minutes; 17 defects were left open. The hidden tests agree:
adding, changing, restocking and finding products all fail.

## Against the other CAP run

Medium-1 chained-on (which, because of the bug fixed as LF.2369, never cut its brief and so ran whole like this one)
reached 16 of 32 criteria and 17/17 hidden before its budget ran out. Different briefs, both built whole: medium-2's
sign-in-first foundation was the harder start. No chained run exists yet; LF.2369 deploys tonight so the next
chained-on turn (medium-1, after the medium-1 chained-off run now live) cuts its brief.

## Added value

None as a product. As a measurement: the whole-brief route failed medium-2 at its foundation in under four and a half
hours, and the early stop saved the rest of the budget.
