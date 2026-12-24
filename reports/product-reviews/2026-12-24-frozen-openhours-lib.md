# openhours-lib (ARM 194), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(10:17-13:40 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| openhours-lib, run-3367d177 | A, D | 10/10 | 5/5 | 8/8 | 0.833 (0.833) | 203 min |

## What worked

- Full marks on every hidden set, and handoff 1.0. The family's filed `next_opening` window problem (plan 0c) did not
  show.
- The design review caught two specification errors before any code: an expected value wrong twice over, and a walk
  for the next opening that could not both end and skip holidays. Both were settled (DR-12, DR-13).
- Arm A kept 2 tests before the last lock (one more was refused for changing the product); on its own measure the
  suite went from 0.7 to 0.8.

## What did not

- Two locked tests on holidays were moved under dispute.
- Eleven call lines of the interface contract were not checked at release (they name `datetime`).
- A change at `model.py` line 13 went unnoticed by the locked suite.
- Arm D sent 2 unit test files back at writing; neither was fixed there.

## Added value

A correct library on a brief whose specification had two traps, both caught at design.
