# csvsum-cli, second run (Measure run 2, arm line 99), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arm:
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on, `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off. Started 20:58, finished
23:31 JST, no pause.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-09a9ad56 | 9/9 | 6/6 | 6/6 | 0.6 (0.9), 10 of 11 | delivered with known defects, honest | 154 min | 7 | 5 / 1 / 5 |

The first run took 93 minutes for the same marks, with the two switches the other way round.

## What happened

- **A test was locked with its own correction attached.** The last review before the lock (21:44) said that no product
  can pass the AC-2 test: four names appear once each, so the first, "Widget", is the most common, and the test expects
  "Gadget". It gave the right value. The suite was locked anyway. The first attempt at the sprint ended at 22:18 with
  that test failing, a dispute found the same fault, and the relock at 22:19 changed that one value.
- **The second attempt (22:19-23:14) was about unit tests**, for a column that mixes numbers and text. The first fix was
  limited to the tests and did not help; the second changed the product, which was wrong.
- **The release hold (23:14-23:31) changed no product code.** It was held for one major finding in `read_rows`. The
  lead wrote a correct work order for it in 14 minutes, and no builder ran. See "Features to improve".
- **That finding is partly wrong.** Run on the shipped product, a quoted field with a line break is read as one record,
  which the finding denies. What is true is narrow: an unquoted cell holding a rare separator such as U+2028 splits the
  row in two (2 rows reported for 1).
- **The unit test listed as "set aside" passes** on the shipped product (69 of 69 in the last run). M2.18 again.

## Features to improve

- **M2.32 (new): a release hold can plan a fix that nobody builds.** After an earlier re-plan, a product that passes all
  its tests keeps every planned file as it is, and the work orders on those files are recorded as done. Of 37 release
  holds in this Measure run so far, 3 ended this way: this one, openhours-lib (arm line 96) and notes-api-change (arm
  line 34). The worker log confirms the cause for the first two; the log of the third is no longer kept.
- **M2.21: a test the reviewer calls impossible must not be locked.** The correction was already written down.
- **A review finding about behaviour should be tried before it holds a release.** One command would have shown that the
  quoted line break works.
