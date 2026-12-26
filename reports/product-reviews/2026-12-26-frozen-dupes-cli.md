# dupes-cli (ARM 282), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 08:24 12-26 JST,
held through the host memory outage (model server killed 08:32), resumed after noon, finished 13:53.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| dupes-cli, run-fc011c93 | A | 10/10 | 5/5 | 10/10 | 0.833 over 12 (0.917) | 1.0 | delivered_with_cuts | 89.5 min |

## What worked

- Full marks on every hidden set after an outage and a resume: the checkpoint carried the run through.
- The suite's own mutation read was 0.833 over 12 changes, all conclusive.

## What did not

- The verdict was "delivered with cuts": the locked suite ended 19 passed, 1 failed, and 4 locked tests were reclassified
  under dispute (`test_ac2_...`, `test_ac3_...`, `test_ac4_...`, `test_ac6_...`). The hidden, quality and capability sets found
  nothing missing, so the "cuts" did not show in the product.
- Six defects were left open (5-run mean 2) and one fix was reverted (mean 0.4). Neither cost a hidden test.
- Arm A was on, but LF.2347 (strengthen the locked suite before its last lock) was not reached; nor were LF.2338 and LF.2349.
- The brief has no acceptance criteria written out (plan 3.00 item 39 covers that family).
