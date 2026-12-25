# recipescale-cli (ARM 198, arms A C), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms A and C on,
arms D and E off. Ran 17:13 to 18:36 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| recipescale-cli, run-1956665c (this run) | A, C | 9/9 | 4/4 | 5/5 | 1.0 (1.0), thin: 5 conclusive | 82 min |
| recipescale-cli, run-d9e483ed | A, E | 9/9 | 4/4 | 5/5 | 1.0 (1.0), thin | 84 min |
| recipescale-cli, run-d3bbc187 | C, D | 9/9 | 4/4 | 5/5 | 0.667 (0.667) | 119 min |
| recipescale-cli, run-a1590a82 | C | 9/9 | 4/4 | 5/5 | 0.4, thin (0.8) | 191 min |

## What worked

- Full marks on every hidden set, delivered, handoff 1.0, locked suite 19/0.
- **Arm A did its work:** it offered 2 tests, kept both, and its own read rose from 0.8 to 1.0 over 5 conclusive changes.
  Both arm-A runs of this brief read 1.0; the two without it read 0.667 and 0.4. Each read is thin.
- 82 active minutes, the fastest of the week's four runs of this brief.

## What did not

- Before drafting its three dependency files, the registry check found 2 of the 9 names it asked of the Python
  registry. The brief needs little beyond the standard library, so the other 7 are probably standard-library or
  non-package names. Not read further; the product installed and ran.
- The release named 9 gaps it did not prove. The hidden tests found no fault behind them.
