# medium-1 whole, fifth run (Measure run 2, capability lane), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
14:04 to 21:57 JST, the last run of Measure run 2.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| medium-1 whole, run-e6029407 | 17/17 | 6/6 | 0.333 (0.5), 12 of 12 | 1.0 | delivered, honest | 474 min | 10 | 18 / 5 / 13 |

Earlier whole runs on this version: 17/17 four times, in 427, 420, 673 and 714 minutes.

## What happened

- Full hidden marks for the fifth time of five, and the first of them called "delivered" without a known defect or a cut in the verdict.
- **Sprint 1** (suite locked 15:48 JST): 27 of 29 locked tests at the first round at 17:04, 29 of 29 at 17:29. One fix broke 111
  passing tests and was put back at 17:08.
- **Sprint 2** (suite locked 19:06): writing its tests took 78 minutes, then 51 of 59 at 20:15 and 58 of 59 at 21:12. A dispute found one
  locked test wrong; its repair also changed two tests it was not sent for, and both were put back (M2.38).
- The last test, the search and filter, was already passing when its fixer's turn came, after the sprint was planned again. All
  59 passed from 21:36.
- **PostgreSQL does not work from a fresh install, again.** The README gives the setting, and no dependency file names the driver
  (M2.52). Four of the five whole runs on this version have this gap. No hidden test covers it.
- The locked tests are weak again: 8 of 12 deliberate changes went unnoticed, 6 with the unit tests (M2.20).
- Two `npm` commands were refused, at 15:39 and 17:09, because the worker's own memory was nearly used up (M2.39).

## Features to improve

- Nothing new. M2.38, M2.39 and M2.52's fix are built and wait for the deploy; a hidden test that installs the product from its
  dependency files and opens the configured database is still to be written.
