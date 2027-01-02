# accesslog-cli, fourth run (Measure run 2, arm line 151), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Both arms off; 17:17 to 18:43 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-0772c46b | 9/9 | 4/4 | 7/7 | 1.0 (1.0), 12 of 12 | delivered, honest | 86 min | 3 | 1 / 0 / 1 |

Earlier runs on this version: 9/9 three times, in 35, 153 and 65 minutes; capability 7/7, 6/7 and 6/7.

## What happened

- The product passed 24 of 27 locked tests as first built and was never changed by a fixer. The other three tests expected paths
  without their leading `/`, which no line of their own input has. The fixer changed nothing and said why, the dispute
  called all three wrong at 18:20 JST, and the repaired suite passed in full at 18:28. This is how M2.49 and M2.61 should have gone.
- The locked tests are as strong as they can be measured: every one of 12 deliberate changes to the product was caught.
- **A false finding cost two rewrites of the specification, 12 minutes.** It said that `<file> --json` and `--json <file>` give two results.
  The specification's second line says "the same one line ... the order of the options does not change the result". It was held as
  "the product cannot work", twice, and then shipped as an open point.

## Features to improve

- M2.50, a second check of the same kind: two descriptions of one result read as two results.
