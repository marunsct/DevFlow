# CAP medium-1 chained-off, 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); b8430861, then c25e5891 from 02:18 JST
(`mixed_versions`). LF.2338 on, `MEDIUM_BRIEF_AS_CHAINED_PARTS` off, so the brief was built whole on a 480-minute
budget. Ran at ten runs at once (00:14-06:14 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Locked suite | Criteria passed | Wall |
|---|---|---|---|---|---|---|---|
| medium-1, run-a891e8ac | 17/17 | 6/6 | 0.167 (0.167) | 0.75 | 26 passed, 1 failed | 15 of 32 | 359 min, **failed** |

## What happened

The run stopped at its foundation sprint, as medium-2 chained-off did on 12-23. The harness's own foundation check
found `POST /auth/refresh` answering 401. The sprint was planned again, and AC-23 still failed after it, so the
escalation stopped the run.

Every hidden and quality test still passes. The hidden set reaches neither token refresh nor the 17 criteria that do
not pass, so 17/17 overstates this product: only 15 of 32 criteria pass. The locked suite caught 0.167 of the planted
bugs.

## Against the other capability runs

| Brief, setting | Hidden | Ended |
|---|---|---|
| medium-2, chained-off (12-23) | 5/20 | failed at the foundation |
| medium-1, chained-off (this run) | 17/17 | failed at the foundation |
| medium-1, chained-on (live since 06:19) | - | built whole: the cut was refused (item 21) |

## Added value

The medium brief still stops at its foundation. The medium-1 hidden set is too thin to show it, and the fix belongs in
the scoring rig, not the harness.
