# isbn-lib and splitbill-cli, third runs (Measure run 2, arm lines 111 and 114), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. isbn-lib:
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on, `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off; 01:32 to 03:46 JST.
splitbill-cli: both on; 02:24 to 03:45 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| isbn-lib, run-001370f5 | 9/9 | 6/6 | 7/7 | 1.0 (1.0), 12 of 12 | delivered with cuts, honest | 133 min | 6 | 3 / 0 / 8 |
| splitbill-cli, run-a8bf42bd | 10/10 | 4/4 | 6/7 | 0.75 (1.0), 12 of 12 | delivered with known defects, honest | 81 min | 10 | 8 / 3 / 3 |

Earlier runs on this version: isbn-lib 9/9 in 109 and 67 minutes, splitbill-cli 10/10 in 88 and 51, both with 7/7 capability.

## What happened: isbn-lib

- The product is right, and ships with AC-1, AC-2 and AC-3 marked as unproven. All 8 failing locked tests are wrong.
- Two shared pieces are at fault. One builder of separated numbers leaves out the last two digits of a 13-digit number. One
  table row takes the first nine digits of an ISBN-13, prefix included, as the body of the ISBN-10.
- The second repair, at 03:28 JST, was nearly complete: 101 of 102 tests passed, against 99 of 107 before. The harness
  called it worse because it ran five fewer tests, and put the wrong suite back. Another repair round kept nothing.
- Two more product fixers then ran on a correct product, and the run escalated. From the first red round to release took 75
  minutes, nearly all spent on the suite's faults.

## What happened: splitbill-cli

- All 11 locked tests passed from the second round, 03:11 JST.
- The product rounds every share down to a cent before adding up (`Math.floor` in `computeBalances`), so balances drift
  over many payments. 10 shared by three gives 6.67, -3.33 and -3.33, which do not add up to 0. The brief rounds each
  balance, not each share. The specification chose it ("shares are divided in cents"), and a unit test pins it.
- A unit test that checks what the program imports was raised as a regression. Two fixers changed nothing, and the sprint
  was planned again; that took about half an hour.
- The release notes that `npm link` exited 1 when the interface contract was checked. Not looked into here.

## Features to improve

- M2.38: judge a repair by which tests still fail, not by how many tests run.
- M2.31 (second case): a rounding step the brief does not state is a rule the specification added. Test it with many
  payments that do not divide evenly.
