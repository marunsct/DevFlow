# isbn-lib (ARM 181, arms D E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms D and E
on, arms A and C off. Ran 22:08 to 22:57 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| isbn-lib, run-95eea069 (this run) | D, E | 9/9 | 6/6 | 7/7 | 1.0 (1.0), 12 of 12 conclusive | 49 min |
| isbn-lib, run-a7ad0a7b | A, E | 9/9 | 6/6 | 7/7 | 0.917 (0.917) | 90 min |
| isbn-lib, run-09d21caa | C, D | 9/9 | 6/6 | 7/7 | 0.917 (0.917) | 125 min |
| isbn-lib, run-ae13b9f3 | C | 9/9 | 6/6 | 7/7 | 0.917 (0.917) | 251 min |

## What worked

- Full marks on every hidden set, handoff 1.0, locked suite 84/0, mutation 1.0. That is the best mutation and the
  fastest time of the week's four isbn-lib runs.
- Arm D checked 1 unit test file at writing, and it was sound.
- When a fixer tried to rewrite the technical specification, which it may not change, the file tool refused and the
  harness declined the rewrite. The run went on.

## What did not

- The release named 10 gaps it did not prove. The hidden tests found no fault behind them.
