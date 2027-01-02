# web-todo and expenses-api, fourth runs (Measure run 2, arm lines 140 and 145), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused. Both arms off in both runs.
web-todo 13:17 to 17:15 JST; expenses-api 15:27 to 17:23 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| web-todo, run-677a2939 | 10/10 | 6/6 | 6/6 | 0.583 (0.667), 12 of 12 | delivered, honest | 238 min | 4 | 6 / 3 / 2 |
| expenses-api, run-3a12b42e | 10/10 | 6/6 | 7/7 | 0.5 (0.75), 12 of 13 | delivered, honest | 117 min | 7 | 4 / 2 / 2 |

Earlier runs on this version: web-todo 10/10 three times, in 76, 119 and 92 minutes; expenses-api 10/10 three times, in 60, 126 and 70.

## web-todo: the slowest of its family by two hours

- **14:59 to 16:02: 63 minutes on a false finding.** The suite was locked at 14:59. A harness check took the suite's own server script
  for a test and sent the suite back to its author twice, for the same line both times (M2.58). The product was first
  measured at 16:06, at 6 of 12.
- 16:06 to 17:12: 6, 9, then 12 of 12. Three real faults: a changed row was not drawn again under the active filter; the message for a
  missing title; the code was 576 lines, where the brief allows 500. It ships with 495 lines in its page, styles and scripts.
- From 12 of 12 to the release took three minutes.

## expenses-api

- 13 of 15 at the first round, 16:20 JST. Two rounds did not find the cause: the validation library turns `true` into the number
  1 before the product's own check runs. It was found at 16:58, in the second plan, from the product's unit tests.
- **A false finding at 17:15:** "Expense lacks field `date`". The column is `date_spent`, and the product gives it as `date`. The fix broke
  three unit tests and was undone; the finding did not hold the release.
- Two plans each were rejected twice because "no work order lists" the suite's own file (M2.34, known).

## Features to improve

- M2.58, from the web-todo run.
- M2.3, second case: schema conformance does not see a column mapped to a field of another name.
