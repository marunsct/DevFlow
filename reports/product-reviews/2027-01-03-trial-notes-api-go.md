# notes-api-go, trial run on the order of work, 2027-01-03

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Started on 8e2ff8c3, resumed on b26e831f and on dfdbfbcec (mixed versions).

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Test rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-e7eb0368 | 9/9 | 8/8 | 9/9 | 0.58 (0.75), 12 of 14 | **not deliverable, wrongly** | 127 min | 5 | 2 / 0 / 3 |

## Why a right product was refused

One unit test fails on what ships: it wants 405 for `PATCH /notes`, the product answers 404. The brief names no such request and the
specification says both. So the CI file is red, and a red CI file refuses a release. The harness has three rules for exactly this, and each
needs the test's file:

1. one fix at release for a failing unit test (LF.2588, new in this version),
2. a test failing in two states of the product beside a green locked suite is set aside,
3. at release the failing test is marked skipped in its file and the step is run again.

The Go runner's report names the package and no file. All three stopped there, without a word. Older Go runs named the compiled program as the
test's file. Fixed for every stack at the one lookup they share (LF.2618).

## Said earlier, not checked again

The code review's finding that a data file holding `"body": null` loads as an empty body. It is about a file the product never writes itself; the
note is honest and does not touch the verdict.

## Time

- The release was held once for a review finding, and a second plan followed (15:33 to 16:22 UTC, 49 minutes). It put right the order of two refusals
  (404 before 400 on an unknown id) and brought in the 404 that the unit test then refused. Hidden and quality tests were not measured before it,
  so what it was worth is not known.
- Each green locked-suite run is followed by a 30 s start of the product, ended at its limit: 15 times in this run, 7.5 minutes. Two remedies are
  built and off until measured (`OWN_START_ENDS_WHEN_IT_LISTENS`, `OWN_START_REUSED_ON_UNCHANGED_CODE`).

## Features to improve

- LF.2618. T6 in the plan: the two switches for the 30 s start, to decide with the next queue.
