# signups-api and notes-api-php, fourth runs (Measure run 2, arm lines 129 and 124), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. signups-api:
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on, `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off; 08:09 to 09:47 JST.
notes-api-php: both on; 06:59 to 09:48 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| signups-api, run-9672227a | 10/10 | 6/6 | 10/10 | 0.417 (0.667), 12 of 15 | delivered, honest | 98 min | 6 | 3 / 2 / 1 |
| notes-api-php, run-2f2f6160 | 9/9 | 8/8 | 9/9 | 0.25 (0.25), 12 of 12 | delivered with known defects, honest | 169 min | 9 | 7 / 2 / 7 |

Earlier runs on this version: signups-api 10/10 in 78, 53 and 169 minutes; notes-api-php 9/9 in 94, 205 and 134.

## What happened: signups-api

- All 10 locked tests passed at the first round, 09:21 JST. One real fault was fixed: an id of very many digits.
- The plan was sent back twice and handed out unfinished, about 11 minutes (M2.34).

## What happened: notes-api-php

- 1 of 20 locked tests passed in the first two rounds: the service answered 500 to everything. It was fixed at 08:35 JST, 19
  passed a minute later, and all 20 at 09:04.
- At release the run was held for two review findings: a note body that is a number, not text, is not refused, and no unit
  test covers it. **The hold built nothing.** Its plan handed out two work orders with no file ("0 of 0 files"), and the
  same findings shipped as open 12 minutes later (M2.32). The brief does say a body is text; no hidden test sends another
  kind.
- Its tests are weak: three of four deliberate faults pass both the locked suite and the unit tests (0.25, against an
  average of 0.617 over five runs). Two fixes that added unit tests were undone.

## Features to improve

- M2.32: a hold whose plan gives no file to anyone is not a hold; send the named files to a fixer.
- Test strength for this stack: look at it in the closing review, with all runs of the brief side by side.
