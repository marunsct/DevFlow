# Repeat batch 1: result (read 12-18 13:10 JST)

Six runs on three first-contact briefs held back from qualification batch 1, on harness 4b4a6c9d (row 6 finished on 26672a3a after a mid-run deploy; marked `mixed_versions`). Ledger: `reports/batches/2026-12-18-repeat-batch-1.md`. Six runs say little statistically; counts are shown, not percentages with intervals.

| Measure | Result |
|---|---|
| Delivered | 5 of 6 (recipescale-cli x2, numerals-lib x2, roombook-api pass 1) |
| Full hidden marks | 6 of 6 (all six passed every hidden test) |
| Delivered at full marks | 5 of 6 |
| Silent loss | 0 of 6 |
| Right product held | 1 of 6 (roombook-api pass 2, disputed: the run's own CI test command failed once on a timing-dependent test of an oversized body; the product passed 10/10) |
| Briefs with both runs delivered at full marks | 2 of 3 (recipescale-cli, numerals-lib); roombook-api: pass 1 yes, pass 2 held |
| Active time | 61, 55, 66, 76, 143, about 155 minutes (median about 71); none over 150 except pass 2 of roombook-api, and its elapsed time included the owner's pauses |
| Failed calls | 0-3 per run, 1-2.7% |

Against Q1-Q9 of qualification batch 1 (rates): Q1 delivered 83% (5 of 6) passes by rate; Q2 right when delivered 5 of 5; Q3 no silent loss; Q4 one held; Q5 two of three briefs (67%, under 75%); Q6 (these six are first-contact) 5 of 6 delivered at full marks; Q8 p90 about 143 minutes (passes, with the paused row near it). With six runs the Q5 and Q4 readings are one run apart from the line either way.

What it adds to batch 1:
- No silent loss in the six, on briefs never run before (batch 1 had 4 of 50 silent losses, 8%). Six runs cannot tell 0% from 8%.
- The false-alarm class repeats: a third right product held by a release check in 56 starts (rows 42 and 50 of batch 1, row 6 here), each a different check (a replay route, a wrapped length rule, a flaky test the run wrote). The stranger replay runs the run's own CI command and a single timing-dependent failure blocks release. Filed: a replay failure that does not reproduce on a second run should be a note, not a blocker.
- Local prompt-cache reads were 0% for the whole repeat batch (the LF.2269 per-request key); fixed by LF.2275 on 26672a3a, 36-62% on the new engine.
