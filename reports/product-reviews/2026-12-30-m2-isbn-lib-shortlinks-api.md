# isbn-lib and shortlinks-api (Measure run 2, queue lines 7 and 8), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both started 16:52-16:53 JST
alongside five other runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|---|---|
| isbn-lib, run-4fb3411c | two-rounds stop | 9/9 | 6/6 | 7/7 | 1.0, 12 of 12 | 1.0 | delivered with known defects (honest) | 109 min (77 / 32) |
| shortlinks-api, run-58a662e0 | LF.2338 | 8/8 | 4/4 | 7/7 | 0.857 (1.0), 7 of 8 | 1.0 | delivered with known defects (honest) | 113 min (80 / 33) |

## What happened

- Both pass every hidden, quality and capability test, and both verdicts under-claim in the safe direction.
- isbn-lib: 6 test rounds, 7 defects left open (5-run mean 1.6) on a product that passes everything hidden, and a
  perfect mutation score: the open defects were the locked suite's, not the product's. The two-rounds stop rule was on
  and did not fire (M2.4 explains why it hardly can).
- shortlinks-api: 4 test rounds, its one defect fixed by the unit tests' own measure; identical-call rate 0.051 against
  a mean of 0.016.
- A third of each run's active minutes were waits for the shared model.

## Features to improve

- Defects left open on a product that passes every hidden test (isbn-lib, notes-api-php, league-api today) point at
  the locked suite holding readings the brief does not make; the review items 3 and 7 replays measured part of this.
