# notes-api-hono (ARM 101, arm D), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arm D
(UNIT_TESTS_RUN_WHEN_WRITTEN) on, arms A, C and E off. Finished 16:40 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Locked suite | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-hono, run-dac5955c (this run) | D | 9/9 | 8/8 | 9/9 | 0.75 (0.833), 12 of 13 conclusive | 1.0 | 17 passed / 0 failed | 66 min |
| notes-api-hono, run-abb0cf02 (earlier today) | A | 9/9 | 8/8 | 9/9 | 0.833 (1.0) | 1.0 | 15/15 | 144 min |

## What worked

- Full marks on every hidden set, delivered, verdict honest, visible 1.0 against hidden 1.0.
- 66 active minutes, against 144 for the arm-A run on the same brief and 91 for the week's all-arms run.
- **Arm D fired:** 3 unit test files were checked when written, and 1 was sent back. None failed to load and no tests
  drifted after rewrites. LF.2338 rewrote one failing unit test file beside the green suite and kept it.

## What did not

- Mutation 0.75 on the locked suite is below the arm-A run's 0.833. Arm A was off here, so the suite was not
  strengthened before the lock. One run per arm is not a measurement.
- The release named 18 gaps it did not prove. The hidden tests found no fault behind them.

## Added value

The same correct service in under half the arm-A run's time, with a somewhat weaker locked suite.
