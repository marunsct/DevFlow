# openhours-lib and league-api (Measure run 2, arm lines 73 and 77), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). openhours-lib was paused 12:20-12:26 JST
for the Docker memory change.

| Run | Arm | Hidden | Quality | Capability | Verdict | Mutation (with unit tests) | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-ed4dbb6f | both on | 10/10 | 5/5 | 8/8 | delivered with known defects | 0.833 (1.0) | 179 min | 7 | 4 / 1 / 3 |
| league-api, run-6095ab27 | `FIXING_ENDS...` on, `UNIT_TESTS...` off | 9/9 | 6/6 | 8/8 | delivered with known defects | 0.667 (0.667) | 162 min | 6 | 6 / 2 / 6 |

Both products met every hidden test, every edge and every capability test, and both were delivered "with known defects".

## openhours-lib: both known defects were already fixed (M2.18)

- The release at 15:21 JST lists two major review findings as open: three missing type checks in `query.py`, and the
  message for a one-digit minute. Work orders at 15:03 were written for them, and the shipped `query.py` has all three
  checks. The shipped `parser.py` handles the one-digit minute as the specification says.
- A dispute reclassified two locked tests. The suite ended 108 passed / 0 failed.

## league-api: the last failing test cannot pass (M2.21)

- The suite ended 23 passed / 1 failed. The failing AC-5 test creates "Summing Lions AC5" and then keeps only the rows
  that contain "Sum AC5". Its own team does not contain that text, so no product can pass it.
- Two disputes were upheld against six AC-5 and AC-6 tests. The corrected suite still held this fault, and AC-5 was
  shipped as "deferred, unproven".

## Features to improve

- M2.18: check open findings against the code that ships.
- M2.21: before the lock, check by script that a marker a test filters on is part of every name that test creates.
