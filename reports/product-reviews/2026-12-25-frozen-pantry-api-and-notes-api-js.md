# pantry-api (ARM 262) and notes-api-js (ARM 270), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on. Both finished
before the model server was killed for host memory at 20:11 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| pantry-api, run-7bcf4685 (this run) | A, C, D | 10/10 | 6/6 | 9/9 | 0.75 (0.875), 8 of 9 conclusive | 112 min |
| pantry-api, run-4b4eb45f | C, D | 10/10 | 6/6 | 9/9 | 0.667 (0.833) | 141 min |
| pantry-api, run-80a3f1fb | D, E | 10/10 | 6/6 | 9/9 | 0.5 (0.75) | 227 min |
| notes-api-js, run-ae386612 (this run) | A | 9/9 | 8/8 | 9/9 | 0.833 (0.917), 12 of 13 conclusive | 87 min |
| notes-api-js, run-1f8a1fd1 | A, C, D, E | 9/9 | 8/8 | 9/9 | 0.917 (1.0) | 179 min |
| notes-api-js, run-17d31638 | A, C, E | 9/9 | 8/8 | 9/9 | 0.667 (0.917) | 103 min |

## What worked

- Both delivered with full marks on every hidden set and handoff 1.0. Locked suites were 10/0 and 18/0, with no gap
  between the visible and hidden scores.
- **Arm A did its work in both.** In pantry-api it offered 2 tests and kept both; its read rose from 0.375 to 0.75,
  matching the scorer's 0.75. It refused 2 more because they changed the product. In notes-api-js it offered 6 and
  kept 5; its read rose from 0.6 to 1.0, and the scorer read 0.833.
- **Arm D fired in pantry-api:** 3 unit test files were sent back at writing and all 3 were fixed there.
- Both were the fastest of the week's runs of their brief (112 against 141 and 227 minutes; 87 against 103 and 179).

## What did not

- Nothing lost. The releases named 10 and 7 gaps they did not prove. The hidden tests found no fault behind them.
