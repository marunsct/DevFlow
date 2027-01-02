# medium-1 whole, fourth run (Measure run 2, capability lane), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
01:50 to 13:43 JST, beside seven other runs for most of it.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| medium-1 whole, run-8ab49148 | 17/17 | 6/6 | 0.25 (0.333), 12 of 12 | 1.0 | delivered with cuts, honest | 714 min | 16 | 27 / 14 / 23 |

Earlier whole runs on this version: 17/17 three times, in 427, 420 and 673 minutes.

## What happened

- Full hidden marks for the fourth time of four, the slowest of them.
- The locked suite passed 0 tests at 03:52 JST, 32 of 35 at 07:04, and after the second sprint's tests were added 54 of 63
  at 07:44. It took from there to 11:42 to reach 67 of 67.
- Much of that time was one seam: the sign-in screen and the page that holds it used different names, and no type check
  ran (M2.43). Then page tests that each press one control on the opening page shaped the product (M2.21).
- The last two hours, 11:42 to 13:43, followed a green suite: unit tests, advice items and a further round of both.
- **PostgreSQL does not work from a fresh install.** The brief asks for it when a database URL is set, and the README says how
  to set one, but no dependency file names the driver. The specification left it out on purpose, "because no database
  server can run here". The release noted it and shipped. No hidden test covers it. Three of the four whole runs on
  this version have the same gap; run-b1cbffdb lists the driver.
- The locked tests are weak again: 9 of 12 deliberate changes went unnoticed, as in two of the earlier runs.

## Features to improve

- M2.52 (new): a driver the brief needs is added when it is found missing.
- M2.43 and M2.21, as filed: both cost this run hours.
