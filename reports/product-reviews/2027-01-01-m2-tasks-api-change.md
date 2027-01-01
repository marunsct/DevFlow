# tasks-api-change (Measure run 2, arm line 75), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arm:
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on, `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off. 12:32-15:26 JST.

| Hidden | Quality | Capability | Run | Locked suite |
|---|---|---|---|---|
| 15/15 | 7/7 | 7/7 | **failed**: not delivered | 0 passed / 38 failed |

KPI ledger: 174 active minutes, 3 test rounds, defects 7 raised / 0 fixed / 21 open. The mutation score was not in the ledger when this was written.

## A working product thrown away (M2.22)

- The workspace the run left behind meets every hidden test, every edge and every capability test. The run stopped with
  "more than half the product" undelivered (14 of 14 criteria).
- The locked suite never reached the service. Its `conftest.py`, written by the model, "never starts a process" and
  expects the service to be listening. Nothing starts it, so all 38 tests were refused a connection, from the lock to
  the end.
- Every signal pointed at the product instead. Seven defects went to the fixer and none closed. The one dispute was
  shown six of the tests and called none wrong.
- The arm then did what it is for: two rounds closed nothing, so fixing ended. That saved time here. But the run treated
  "nothing moves" as the product's failure, when a suite that never changes its answer is also a sign of a broken suite.

## Features to improve

- M2.22, first of all its parts: a suite whose every test is refused a connection is the suite's fault. Send it back to
  its author before any fixer sees it.
- When fixing ends because nothing moved, check that the suite can reach the product before the run is failed.
- This run counts as a harness loss in the totals, not as a product loss.
