# numerals-lib, second run (Measure run 2, arm line 81), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. Not paused.
15:26-16:03 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised |
|---|---|---|---|---|---|---|---|---|
| numerals-lib, run-e547d221 | 8/8 | 6/6 | 6/6 | 1.0 (1.0), only 4 conclusive of 5 tried | delivered, honest | 36 min | 1 | 0 |

## What happened

- Full marks at the first test round, with no defect raised. The locked suite ended 92 passed / 0 failed.
- The suite was locked with eight review remarks open, one of them about its own running time. None pointed at a fault
  in the product.
- At 16:03 JST one test sandbox was stopped for memory while the release ran the suite many times over, which is when
  the mutation check runs. The Docker VM had 6.7 GB free, so this looks like a deliberately broken loop meeting the
  sandbox's own limit. I did not capture which change it was. It cost the run nothing.

## Features to improve

- Nothing new. Five mutation changes are too few to compare; small libraries need more places to change.
