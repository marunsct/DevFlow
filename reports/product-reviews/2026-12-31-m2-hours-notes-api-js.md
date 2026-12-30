# hours-cli and notes-api-js (Measure run 2, queue lines 28 and 31), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). hours-cli: LF.2338 and the two-rounds stop
both on, ran 02:23 to about 04:45 JST. notes-api-js: the two-rounds stop on and LF.2338 off, ran 03:48 to about 04:48 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| hours-cli, run-7985cde7 | 9/9 | 6/6 | 8/8 | 0.667 (1.0), 12 of 12 | 1.0 | not deliverable (honest: under-claims) | 137 min (89 / 47) | 15 | 27 / 3 / 9 |
| notes-api-js, run-0ad3b86a | 9/9 | 8/8 | 9/9 | 0.833 (0.917), 12 of 14 | 1.0 | delivered with known defects, honest | 58 min (35 / 23) | 3 | 2 / 0 / 1 |

## What happened

- hours-cli: full hidden marks, yet the run says it is not deliverable. AC-8 ("the test suite runs headlessly and reports
  pass/fail by itself") was tested from inside the locked suite by running `npm test` and `npm run test:acceptance`.
  So it failed whenever any unit test failed, and the acceptance run invoked itself. The unit failures were real: the
  usage messages read `parseArgs` error properties that do not exist on Node 24, and the fixer's attempt was reverted
  for breaking other unit tests. They cost no hidden test. In all: 15 rounds, 27 defects raised, 7 fixes reverted
  (5-run mean 0.2), 9 left open (mean 0.2). Filed as M2.10.
- This is the third under-claim in Measure run 2 (league-api and guestbook-app, M2.9, were the others). Each comes from
  a locked test the harness cannot make pass on a product the hidden tests accept.
- notes-api-js: clean. Full marks in 3 rounds and 58 minutes, with a high mutation score.

## Features to improve

- M2.10 (new): prove a criterion about the test suite itself from the harness's own run of the test commands.
