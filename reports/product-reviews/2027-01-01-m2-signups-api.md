# signups-api, second run (Measure run 2, queue line 53), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). LF.2338 on, the two-rounds stop off.
03:41-04:4x JST, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| signups-api, run-1e081008 | 10/10 | 6/6 | 10/10 | 0.333 (0.75), 12 of 14 | delivered, honest | 53 min | 3 | 2 / 1 / 1 |

## What happened

- Full marks in 53 active minutes. Round 0 found requests at the edges of the interface contract not handled
  (`GET /workshops/{workshop_id}/people` at an unknown id); it was fixed.
- The identical-call rate is 0.0 here, against 0.101 on the first signups-api run of Measure run 2. That high rate is
  not tied to the product.
- Mutation score 0.333 (5-run mean 0.68): the locked suite caught 4 of 12 conclusive changes, the unit tests 9.
  `redundant_read_rate` 0.136 (mean 0.045).

## Features to improve

- None specific to this run. The low locked-suite mutation score and the redundant-read rate join the recurring notes
  to total at the end of Measure run 2.
