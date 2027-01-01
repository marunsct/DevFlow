# notes-api-js (Measure run 2, arm line 93), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). The two-rounds stop on, LF.2338 off.
Not paused. 18:45-20:56 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-js, run-a2a0b808 | 9/9 | 8/8 | 9/9 | 0.667 (0.75), 12 of 13 | delivered with known defects, honest | 130 min | 12 | 14 / 10 / 4 |

## What happened

- Full marks, in 130 active minutes against 61 for the run reviewed earlier today. The locked suite passed in full at the
  first release hold (20:07 JST); the rest was a second and third attempt over things no locked or hidden test covers.
- **The harness argued with itself (M2.30).** The specification says a note's `body` that is not text becomes `""`
  (AC-15). The harness's check of requests at the edges says such a request must be refused, and raised it as a defect
  six times between 19:49 and 20:48 JST. Fixers changed the product to refuse it; the specification and the unit tests
  written from it pulled the other way. The brief does not decide the case.
- It ended with the product and its README refusing the value, the specification still saying the opposite, and three unit
  tests that follow the specification marked as skipped.
- Of the three review findings listed as open, the shipped code already answers two: a failed write now puts the stored
  notes back, and the start returns the server itself (M2.18).

## Features to improve

- M2.30: the edge check should read what the specification says about the field before it calls an answer wrong.
