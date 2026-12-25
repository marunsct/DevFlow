# textkit-lib (ARM 256, arms C D E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms C, D and E
on, arm A off. Ran 17:22 to 18:02 JST beside six to seven other runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| textkit-lib, run-027633f3 (this run) | C, D, E | 8/8 | 7/7 | 7/7 | 1.0 (1.0), thin: 2 conclusive | 39 min |
| textkit-lib, run-149d238c (earlier 12-25) | D | 8/8 | 7/7 | 7/7 | 0.875 (0.875) | 135 min |
| textkit-lib, run-0c20098e | A, C, D, E | 8/8 | 7/7 | 7/7 | 1.0 (1.0), thin | 62 min |
| textkit-lib, run-d47a8534 | none | 8/8 | 7/7 | 7/7 | 1.0 (1.0) | 70 min |

## What worked

- Full marks on every hidden set, delivered, handoff 1.0, locked suite 35/0, visible 1.0 against hidden 1.0.
- 39 active minutes, the fastest of the week's four textkit-lib runs (the others took 62 to 135 minutes).
- The release named 6 gaps it did not prove, and the hidden tests found no fault behind them.

## What did not

- The mutation read is thin: only 2 conclusive changes, so it is not compared.
- Neither arm D (unit tests run when written) nor LF.2338 was reached. This run says nothing about either.
