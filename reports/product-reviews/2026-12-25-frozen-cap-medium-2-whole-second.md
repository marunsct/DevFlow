# CAP medium-2 whole (second), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. Capability lane: built whole
(`MEDIUM_BRIEF_AS_CHAINED_PARTS` off), LF.2338 on, the brief confirmed as large. It was paused by me at 02:31 JST
(Docker VM memory, plan item 26), resumed at 06:54 JST as the only live run, and stopped itself at 08:36 JST.

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active | Ended |
|---|---|---|---|---|---|---|
| medium-2, run-778acb28 | 10/20 (0.5) | 5/6 | 0.417 (0.5) | 0.944 (suite 17 passed / 1 failed) | 152 min (262 paused) | stopped (DR-17): sprint 1 not accepted after two re-plans |

The frozen week's two earlier medium-2 runs scored 1/20 (whole) and 5/20 (chained off).

## What happened

- **The run was stopped by a false defect of the harness's own.** The foundation smoke takes the contract's first due
  create as "one record of the main resource". It skipped sign-in and sign-up paths but not `POST /auth/refresh`, so
  it sent the refresh route the sign-in's access token, was answered 401, and raised one blocking defect. While it
  was open every other defect waited, a fix round changed nothing, and the run stopped.
- **The same false smoke is in seven runs' transcripts, all medium runs, all failed**: both medium-2 whole runs
  before this one (1/20, 5/20), three CAP medium-1 runs from 12-23, and the 12-17 medium run. It is now LF.2376
  (plan item 35).
- **What the hidden tests failed on is order handling.** Ten of the twenty failures are order requests answered 400
  where the brief asks 201, 409 or 422 (place, cancel, list, summary, malformed lines), and `test_requests_need_a_valid_token`
  got 400 for a missing token, not 401. Those defects were held back behind the false smoke while sprint 1 was
  re-planned, so the fixers never reached them.
- **Visible 0.944 against hidden 0.5** (gap +0.444): the run's own suite checked accounts and products well and
  orders far less.

## Fix

LF.2376: the smoke's create is never an account route (an `auth` segment, refresh, logout, sign-out, password,
verify, confirm), and a create the contract reads back is taken before one it does not. Outcome-changing on every
medium run, so it is deployed in the frozen week, with the held LF.2371-2375, at the 12-25 gap with no run live.
