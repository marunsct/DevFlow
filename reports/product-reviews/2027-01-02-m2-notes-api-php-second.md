# notes-api-php, second run (Measure run 2, arm line 107), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. 00:03 to 02:17 JST, not
paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-php, run-bf0036db | 9/9 | 8/8 | 9/9 | 0.5 (1.0), 12 of 12 | delivered, honest | 134 min | 11 | 10 / 3 / 7 |

The first run took 205 minutes and 14 rounds, and was not deliverable because of stale evidence (M2.18). Its mutation
score was 0.5 (0.5). The scorer marks 0.5 as a regression against the five-run mean of 0.667.

## What happened

- All 10 locked tests passed in the first hour. The rest of the run was mostly about one question: what to do with a
  `body` that is a list or an object.
- The specification answers it: the request is not refused, and `""` is stored. The harness's edge check demanded a
  refusal.
- The product changed sides three times. It refused at 01:11 JST, the re-plan of 01:33 removed the refusal, and the
  check raised the defect again, so it refused once more at 01:39. That broke the unit tests written from the
  specification, and the sprint was planned a third time.
- The third plan kept the refusal and turned the unit tests round. `testAPostWithAnArrayBodyStoresAndReturnsAnEmptyString`
  now asserts a 400. The specification was not changed, so the product shipped against it.
- Two mutation defects followed. One was fixed; the other was closed when a unit test was measured to catch the change.
  The release had no hold.

## Features to improve

- M2.30 (third case): settle the disagreement once, as a ruling, and change the specification, the tests and the check
  together. Here it cost two further attempts, and left a specification and a test name that say the opposite of the code.
- The locked suite notices half of the deliberate changes, and the unit tests notice all of them. Count this with the
  other low mutation scores at the end.
