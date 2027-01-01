# tasks-api and notes-api-go, fourth runs (Measure run 2, arm lines 118 and 119), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. tasks-api:
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` and `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` both on; 04:13 to 06:57 JST.
notes-api-go: both off; 04:18 to 07:04 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| tasks-api, run-0c5ebb4e | 10/10 | 7/7 | 8/8 | 0.417 (1.0), 12 of 13 | delivered, honest | 164 min | 8 | 4 / 4 / 0 |
| notes-api-go, run-98861eb9 | 9/9 | 8/8 | 9/9 | 0.5 (0.833), 12 of 14 | delivered with known defects, honest | 166 min | 9 | 4 / 0 / 5 |

Earlier runs on this version: tasks-api 10/10 in 106, 96 and 154 minutes; notes-api-go 9/9 in 123, 80 and 101 minutes.

## What happened: tasks-api

- Built in two sprints. When the second sprint's tests were locked at 06:08 JST, all 28 already passed: the first sprint
  had built the whole product. The second sprint still took 49 minutes, for small corrections and unit tests.
- Writing the second sprint's tests took 42 minutes and five review rounds.

## What happened: notes-api-go

- All 10 locked tests passed from 05:32 JST, after one wrong test was disputed and correctly repaired. Release came 92
  minutes later. That time went on unit tests about a `null` or non-text `body`, and on JSON answers for unknown paths.
- The report is wrong about two things. It says the JSON answers for 404 and 405 are not built, and that
  `server_test.go` does not exist. Both are in the shipped product (`server.go`, the `/` handler). The findings were
  copied from before the work that closed them.
- Two compiled files, 19 MB together (`notes_api`, `notes_api.test`), are committed in the product.

## Features to improve

- M2.36 (third case): check each open finding against the shipped code before it is written into the report.
- M2.22: remove what the run itself created before release; compiled files as well as test data.
- New idea, not filed as a fault: when a sprint's new tests all pass at the lock, go straight to its review.
