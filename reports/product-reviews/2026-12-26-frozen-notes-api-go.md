# notes-api-go (ARM 129), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 19:34 to 20:49
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-eb1c499c | A, D, E | 9/9 | 8/8 | 9/9 | 0.667 over 12 (0.833) | 0.875 | delivered | 73.5 min |

## What worked

- Full marks on every hidden set and a plain "delivered" verdict; the locked suite ended 11 passed, 0 failed.
- Arm A fired: 4 tests offered, 2 kept (2 refused as never run), and the suite's read before its last lock went 0.7 to
  0.8 over 10 conclusive changes. The final read was 0.667 over 12 (0.833 with the unit tests).
- Arm D (LF.2349) checked both test files as they were written; none needed sending back.

## What did not

- Handoff 0.875: the start command does not read its port from the environment (`start_reads_its_port`).
