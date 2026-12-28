# hours-cli (ARM 300), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 04:21 to 06:15 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| hours-cli, run-67070b14 | A | 9/9 | 6/6 | 8/8 | 0.917 (1.0) | 1.0 | delivered with known defects | 113 min |

## What happened

- Every hidden, quality and capability test passes. The two port and configuration checks of the handoff do not
  apply to a command-line tool.
- Arm A (LF.2347) fired: 7 tests offered, 2 kept. 3 were refused for noticing no change, 1 for quoting nothing and 1
  for never running. The run's locked suite rose from 0.8 to 1.0 over 10 conclusive changes. The scorer's own pass
  reads 0.917, 1.0 with the unit tests.
- The suite was locked with ten review notes still open. Most say a test's figures are matched too loosely to catch
  a wrong report. One says the suite's `npm link` writes a global link that nothing removes.
- At release the contract line `npm link` exited 226. The run's sample-file commands all exited 1, so 11 contract
  lines and the byte-order-mark check went unchecked. The hidden tests, run by the scorer, pass.

## Filed

Nothing new.
