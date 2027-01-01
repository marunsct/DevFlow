# notes-api-go (Measure run 2, arm line 71), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-47343bb6 | 9/9 | 8/8 | 9/9 | 0.583 (0.583), 12 of 15 | delivered, honest | 80 min | 9 | 7 / 4 / 7 (KPI ledger counts) |

## What happened

- Full marks. The locked suite ended 15 passed / 0 failed.
- The first build did not start for the acceptance suite. One rewrite of `server.go` fixed that.
- AC-15 (`start.sh`) and a failing unit test used up the first attempt's fix rounds, so the sprint was planned again.
  The failing unit test was raised again in the second attempt.
- The suite was locked with nine review findings still open, among them weak checks of the list after a delete or an
  update. The hidden tests found no fault behind them.
- The unit tests add nothing to the mutation score (0.583 with and without them). For `main.go` line
  97, one fix was tried; its new tests noticed nothing and were removed. The release note says only that the sprint had
  "no fix round to spare", which leaves that attempt out.

## Features to improve

- Each rewrite request in the unit-test repair carried about 110,000 characters, and several fixes in a row left the
  same test failing. This is one more case for the unit-test arms this Measure run compares.
- Mutation stays low on a small service: one more data point for the note to be totalled at the end.
