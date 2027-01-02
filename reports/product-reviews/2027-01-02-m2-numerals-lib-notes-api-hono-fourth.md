# numerals-lib and notes-api-hono, fourth runs (Measure run 2, arm lines 156 and 155), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| numerals-lib, run-74f33cd2 | both | 8/8 | 6/6 | 6/6 | 1.0 (1.0), 9 of 10 | delivered, honest | 62 min | 2 | 2 / 0 / 2 |
| notes-api-hono, run-15063b79 | none | 9/9 | 8/8 | 9/9 | 0.5 (0.917), 12 of 12 | delivered, honest | 85 min | 3 | 1 / 1 / 0 |

Every earlier run of both on this version also had full marks; numerals took 36 to 43 minutes, hono 62 to 101.

## What happened

- **numerals-lib** was right as first built: 71 of 74 locked tests passed and the three others were wrong, as the dispute ruled.
  - Two fixers were sent to the right product first, and neither changed the result. The dispute came at 19:57 JST, 13 minutes after the
    first round; the repaired suite was locked at 20:03.
  - The repair corrected tests it was not sent for three times, and each was put back (M2.38, M2.42).
  - The plan was sent back twice for naming the suite's own file (M2.34), so this run took 20 minutes more than the others.
- **notes-api-hono** passed every locked test at the first round after one repair of the suite. The one change no test noticed got
  a unit test. One command was refused at 19:49 JST because the worker's own memory was nearly used up (M2.14, M2.39).

## Features to improve

- Nothing new. M2.14, M2.34, M2.38, M2.39 and M2.42 are built and wait for the deploy.
