# notes-api-stale-knowledge (ARM 92) and splitbill-cli (ARM 116), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on. Both started
after the model server was restarted (20:13 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-ca48680b (this run) | A, C, E | 9/9 | 9/9 | 9/9 | 1.0 (1.0), 12 of 12 conclusive | 84 min |
| notes-api-stale-knowledge, run-70e91024 | A, D | 9/9 | 8/9 | 9/9 | 1.0 (1.0) | 266 min |
| notes-api-stale-knowledge, run-c17478bf | A, C, D, E | 9/9 | 9/9 | 9/9 | 0.8 (0.9) | 304 min |
| splitbill-cli, run-76450195 (this run) | A, D, E | 10/10 | 4/4 | 7/7 | 0.917 (1.0), 12 of 12 conclusive | 49 min |
| splitbill-cli, run-0c4e1229 | A, E | 10/10 | 4/4 | 7/7 | 0.833 (0.917) | 220 min |
| splitbill-cli, run-442c52e8 | A, C | 10/10 | 4/4 | 6/7 | 0.583 (0.667) | 162 min |
| splitbill-cli, run-c44df2ba | C, D | 9/10 | 4/4 | 5/7 | 0.833 (1.0) | 147 min, false acceptance |

## What worked

- **Both runs scored full marks on every hidden set**, including the capability sets that two earlier splitbill runs
  missed. Both had handoff 1.0, and their locked suites were 14/0 and 20/0.
- **Arm A did its work in both:**
  - stale-knowledge: it offered 8 tests and kept 3, refusing 5 that noticed no change. Its read rose from 0.8 to
    1.0, and the scorer read 1.0.
  - splitbill: it offered 6 and kept 3, and its read rose from 0.9 to 1.0. The scorer read 0.917, and 1.0 with the
    unit tests.
- **Arm D fired in splitbill:** 3 unit test files were sent back at writing, and all 3 were fixed there.
- **Each was by far the fastest run of its brief this week:** 84 minutes against 266 and 304, and 49 minutes against
  147 to 220.

## What did not

- Nothing lost. The releases named 10 and 16 gaps they did not prove. The hidden tests found no fault behind them.
