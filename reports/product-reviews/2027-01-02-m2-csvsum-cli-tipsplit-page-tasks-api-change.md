# csvsum-cli, tipsplit-page (fourth runs) and tasks-api-change (Measure run 2, arm lines 123, 125 and 116), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), none paused.

- csvsum-cli: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off; 06:40 to 08:03 JST.
- tipsplit-page: both on; 07:05 to 07:57 JST.
- tasks-api-change: the first off, the second on; 04:04 to 08:04 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-7904afe3 | 9/9 | 6/6 | 6/6 | 0.833 (0.917), 12 of 13 | delivered, honest | 84 min | 5 | 2 / 1 / 0 |
| tipsplit-page, run-7ff45135 | 9/9 | 5/5 | 5/6 | 0.667 (0.667), 12 of 17 | delivered, honest | 51 min | 1 | 0 / 0 / 0 |
| tasks-api-change, run-94906de3 | 15/15 | 7/7 | 7/7 | 0.333 (0.333), 12 of 14 | delivered with known defects, honest | 240 min | 7 | 8 / 1 / 8 |

Earlier runs on this version: csvsum-cli 9/9 in 99, 93 and 154 minutes; tipsplit-page 9/9 in 78, 87 and 49.
tasks-api-change was last reviewed in `2027-01-01-m2-tasks-api-change.md` (15/15 in a failed run).

## What happened: csvsum-cli and tipsplit-page

- csvsum-cli passed 33 of 35 locked tests at once and all 35 a minute later. One more plan and round then took 15 minutes.
- tipsplit-page passed all 10 at the first round, with no defect raised. It lost one capability check: a very large bill
  (987,654,321.10) makes the page wider than a 375-pixel phone screen. The locked suite has no such case.

## What happened: tasks-api-change

- **The product ships its tests' data as live data.** `tasks-api/data/tasks.db` is committed with 121 accounts, 145
  sign-in tokens and 913 items, and `start.sh` uses that folder when `DATA_DIR` is not set. A new owner starts with
  strangers' accounts whose tokens still work. Checked in the released commit.
- The cause is the workaround for M2.22: the suite never had a service, so a fixer's plugin started the product on its own
  `data` folder. Every test run since has added to it.
- The same folder keeps one of the product's unit tests red: its account already exists, so signing up answers 409. That
  was known at release. Unit tests are not recorded on existing code (M2.37), so no fixer was sent for it.
- The hold for three review findings was planned three times, each plan rejected over files the product makes itself (M2.34).
  Two findings it was held for, the one-step `PATCH` and the error answer, are still reported open at release.

## Features to improve

- M2.22 first, now with a privacy side: a run's own data must never ship, above all accounts and tokens.
- M2.34 and M2.37, as filed.
- Test design for pages: one test with the longest value the page must show, at phone width.
