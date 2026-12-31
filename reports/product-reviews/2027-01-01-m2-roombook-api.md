# roombook-api, second run (Measure run 2, queue line 58), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. 05:22-06:4x JST, not
paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Verdict honesty |
|---|---|---|---|---|---|---|
| roombook-api, run-2fead67b | 10/10 | 5/5 | 6/6 | 0.5 (0.917), 12 of 13 | delivered | honest |

## What happened

- Full marks, delivered. The first roombook-api run of Measure run 2 also had 10/10 hidden tests; both runs are honest.
- Rounds 0 and 1 had 7 failing unit tests (`test_create_bo...`, booking creation), fixed by the last round.
- `identical_call_rate` 0.061 (5-run mean 0.016) and 1 fix reverted (mean 0) are past their flags. Neither cost a
  test.

## Features to improve

- None new. Count the identical-call rate with the recurring notes.
