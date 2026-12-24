# CAP medium-1 chained-on (built whole), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on,
`MEDIUM_BRIEF_AS_CHAINED_PARTS` on, but the cut was asked and refused (each part must be green; plan item 21), so the
brief was built whole on a 480-minute budget. Ran at ten runs at once (06:19-14:42 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Locked suite | Wall |
|---|---|---|---|---|---|---|
| medium-1, run-a58725fc | 17/17 | 6/6 | 0.167 (0.167) | 0.75 | 45 passed, 12 failed (57 tests, 32 criteria) | 503 min, **failed** |

## What happened

- Unlike the chained-off run of the night, this one got past its foundation: it reached the second of its two
  sprints and was writing that sprint's acceptance tests when it stopped.
- **It failed on its whole-run budget**: 502 active minutes against 480 for a red brief, so no new work was started.
  121 of those minutes were waiting on the model; on the paced clock (LF.2371, built, not deployed) it would read 381,
  inside the budget. The fourth run of the week stopped this way, and the first on a medium brief.
- The suite locked at its fourth round with gaps still open, among them the page test of the hand-a-task-to-a-team
  flow (AC-27).

## Against the other capability runs

| Brief, setting | Hidden | Ended |
|---|---|---|
| medium-2, chained-off (12-23) | 5/20 | failed at the foundation |
| medium-1, chained-off (12-24) | 17/17 | failed at the foundation; 15 of 32 criteria |
| medium-1, chained-on, built whole (this run) | 17/17 | failed on the budget in its second sprint; locked suite 45 of 57 |
| medium-2, whole (live since 14:46) | - | - |

## What it shows

The hidden set does not reach most of this brief: 17/17 twice, on runs that ended at different places. The locked
suite is the better read here, and it is weak (0.167 of the planted changes caught). Scoring a medium run takes more
than the 15 minutes the routine allows: the mutation step finished on its own after the time-out, and its result,
the quality read and the KPI row were added after.

## Added value

Further through medium-1 than any run this week, stopped by time spent waiting on a shared server.
