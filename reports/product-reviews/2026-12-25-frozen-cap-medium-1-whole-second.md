# CAP medium-1 whole (second), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e (LF.2371-2376) throughout. LF.2338 on,
`MEDIUM_BRIEF_AS_CHAINED_PARTS` off (built whole). Ran 09:02 to 16:12 JST beside four to nine ARM runs.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Locked suite | Wall |
|---|---|---|---|---|---|---|
| CAP medium-1 whole, run-927bfecd (this run) | 17/17 | 6/6 | 0.5 (0.5), 12 of 12 conclusive | 1.0 | 75 passed / 0 failed | 430 min, completed |
| medium-1, run-a58725fc (12-24, chained-on, built whole) | 17/17 | 6/6 | 0.167 (0.167) | 0.75 | 45 passed, 12 failed | 503 min, failed |
| medium-1, run-a891e8ac | 17/17 | 6/6 | 0.167 (0.167) | 0.75 | 26 passed, 1 failed | 359 min, failed |

## What it shows

- **This is the first medium run to complete since LF.2376.** Before it, seven medium runs had failed on a false
  foundation-smoke defect: the smoke took an `/auth/...` route as the main resource. This run passed the foundation and
  finished, with a green locked suite of 75 tests.
- The hidden score matches the earlier medium-1 runs (17/17, 6/6), which all delivered the product before failing.
  What changed is the outcome: completed instead of failed, handoff 0.75 to 1.0, and mutation 0.167 to 0.5. The locked
  suite now kills half of the 12 changes tried.
- Visible 1.0 against hidden 1.0, so the gap is 0. The verdict-honesty check is ok.
- Active minutes equal wall minutes (430.2): the KPI excluded no time.

## Still open

- 430 minutes is long for a brief that a run can deliver in full. The time limit that adjusts to model speed and
  waits (asked for by the owner 12-24) is plan §3.00, for after the frozen week.
- Mutation 0.5 leaves six survivors. Arm A (LF.2347, the locked suite strengthened before its last lock) was not reached; LF.2338 fired 5 times (2 kept, 3 put back).

## Next

CAP medium-2 whole, run-3b93d371, started 16:42 JST.
