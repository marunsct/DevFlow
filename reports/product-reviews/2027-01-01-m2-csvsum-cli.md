# csvsum-cli (Measure run 2, queue line 78, arm line 69), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arm: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`
on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. The RAM guard paused it 10:23-10:31 JST (7.6 paused minutes).

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-7aca523a | 9/9 | 6/6 | 6/6 | 0.667 (0.833), 12 of 12 | delivered, honest | 93 min | 4 | 6 / 1 / 1 |

## What happened

- Full marks. Round 0 failed five criteria: AC-2 (per-column empty counts), AC-5 (semicolon files), AC-6 (quoted
  commas), AC-7 (`--json`) and AC-8 (error exits).
- The fixer said the AC-2 test could not pass for any product, and changed nothing. The harness did not let it rewrite
  the test. The QA lead judged the dispute and found two locked tests wrong: AC-2 and AC-8.
  - The AC-2 test's last row was all empty cells (`,,`), and a CSV reader can skip that row as a blank line.
  - The relocked test gives that row a value in column C, so it is a real row.
  - AC-2 then passed in round 1, and the locked suite ended 35 passed / 0 failed.
  - This is the second dispute in this Measure run to catch a wrong locked test (after textkit-lib). M2.12's
    wordstats-cli loss is the case where nothing caught one.
- Round 1 raised one mutation defect (summarize.py line 56, `==`). It was fixed with a unit test that fails with the
  change.
- The RAM guard's pause (M2.17: other runs' test sandboxes draining the Docker VM) cost 7.6 minutes and no test.

## Features to improve

- M2.12: a locked test that a dispute could have corrected was never disputed in wordstats-cli. This run shows the
  dispute path works once a fixer raises it. The Fix batch should make sure a unit test that fails beside a green
  locked suite also leads to a judgement against the brief.
- Mutation 0.667 on a CLI is in line with the other small CLIs. It is one more data point for the low-mutation note
  to be totalled at the end.
