# polls-api (ARM 100), 2026-12-25 (second)

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arm D on (`UNIT_TESTS_RUN_WHEN_WRITTEN`), arms A,
C and E off, LF.2338 on. Ran beside five or six other runs (11:23-13:01 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-da298bac | 9/9 | 6/6 | 0.75 (0.833) | 1.0 (suite 40 passed / 0 failed) | 98 min |

## What happened

- **Delivered, where this morning's polls-api run was not.** The earlier run (`2026-12-25-frozen-polls-api.md`) scored
  9/9 hidden but was ended not deliverable by a release probe that held a body-less `POST /polls/{id}/close` to a
  specification-only rule (plan 3.00 item 33). This run completed with nothing of the kind; one run does not show
  whether item 33 is gone or was simply not met.
- **Arm D at work:** 4 unit test files checked as written, 5 sent back and all 5 fixed then.
- **One assumption at intake** (whether "no two options the same" ignores case) was kept as the brief states it, and no
  hidden test asked otherwise.
