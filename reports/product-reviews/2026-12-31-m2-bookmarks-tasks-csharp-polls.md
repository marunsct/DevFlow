# fullstack-bookmarks, tasks-api, notes-api-csharp, polls-api (Measure run 2, queue lines 37 and 39-41), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338 on for bookmarks, tasks-api and
polls-api; the two-rounds stop on for bookmarks, tasks-api and notes-api-csharp. Started 06:52-07:52 JST, finished by
about 09:45 JST, alongside the other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-8fdd106c | 8/8 | 7/7 | 7/7 | 0.583 (0.667), 12 of 14 | delivered with cuts, honest | 169 min (117 / 53) | 15 | 21 / 6 / 4 |
| tasks-api, run-3b9dd8ab | 10/10 | 7/7 | 8/8 | 0.25 (0.833), 12 of 15 | delivered, honest | 106 min (70 / 36) | 9 | 5 / 3 / 0 |
| notes-api-csharp, run-68489b3c | 9/9 | 8/8 | 9/9 | 0.6 (0.6), 10 of 12 | delivered with known defects, honest | 98 min (68 / 30) | 6 | 5 / 2 / 5 |
| polls-api, run-a4a6cf0f | 9/9 | 6/6 | 6/6 | 0.5 (0.833), 12 of 14 | delivered with cuts, honest | 107 min (68 / 39) | 12 | 7 / 4 / 2 |

All four handoffs score 1.0.

## What happened

- Every hidden, quality and capability test passes in all four runs.
- fullstack-bookmarks: the heaviest, with 15 rounds and 21 defects raised. A page defect (white text on white in the dark
  scheme) and a styling fault were fixed. A unit file failed while the locked suite passed. The repeated-read and
  identical-call rates were about twice their means.
- tasks-api: the `bash start.sh` contract line was refused to the testing role again (M2.1). Its locked suite kills only 3
  of 12 mutations; with the unit tests, 10.
- notes-api-csharp: AC-18 (invalid input refused without storing) shipped deferred and unproven. One locked test still
  failed at release, yet the hidden tests all pass. The empty-body `POST /notes` had answered 500 in round 0. This is the
  second csharp run in Measure run 2 with full hidden marks under a cautious verdict.
- polls-api: 12 rounds. The identical-call rate was 0.10, against a mean of 0.017. That is the second run tonight above 0.09,
  after signups-api (0.10).

## Features to improve

- Repeated identical calls: signups-api 0.101 and polls-api 0.102 both far above their 5-run means, with tipsplit-page,
  fullstack-bookmarks and notes-api-csharp high on redundant reads. Two runs above 0.09 is now a recurring note: sum it
  over Measure run 2 at its end before filing.
- M2.1 again (tasks-api).
