# web-todo-react, second run (Measure run 2, arm line 105), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arm:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. 23:02 JST on 01-01 to
01:02 on 01-02, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| web-todo-react, run-0425eee7 | 10/10 | 6/6 | 6/6 | 0.75 (0.833), 12 of 13 | delivered with known defects, honest | 120 min | 9 | 7 / 2 / 4 |

The first run had the same hidden and quality marks in 86 minutes and 6 rounds, with the arms the other way round.

## What happened

- All 14 locked tests passed from 00:11, 69 minutes into the run. The other 51 minutes went on colour contrast in the
  dark scheme, two more plans and a release hold.
- **A rule stopped a test, and the run was then held for the missing test (M2.32).** The lead planned a contrast test in
  `tests/App.test.tsx`. The file was kept "as the best attempt had it" and the work order recorded as done. The
  milestone review found the test missing and the release was held at 00:48. The hold's plan kept the same file, so
  nothing was written, and the product shipped with the finding open at 01:02.
- **Two defects outlived the failure they described.** "12 acceptance tests stop at a shared step" and "the product
  reports errors while it loads" were raised when nothing passed. Both were sent to fixers after the suite passed 14 of
  14, stayed open as "unverified", and counted as open when the sprint was planned again.
- The contrast itself was fixed; what is missing is the test that would keep it.
- A dispute corrected the phone layout test (AC-16).

## Features to improve

- M2.32: a work order that adds to a kept file is new work and must go to its builder.
- M2.36 (new): a defect raised from the acceptance suite closes when the whole suite passes.
