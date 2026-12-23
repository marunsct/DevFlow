# pantry-api, 2026-12-23 (shakedown, sealed; the last one)

run-06d6d339, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on, on
57de4b64 (one version). Started 08:04 JST, finished 10:36 JST, wall 152 minutes.

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 10/10 | 6/6 | 8/9 | 0.667 (0.833 with unit tests) | all present | none |

## What worked

- Every hidden and quality test passes; the verdict "delivered" was honest for what the brief and the hidden tests ask.
- Arm A kept all 3 of its offers, and its own score rose from 0.6 to 0.9. LF.2338 kept 1 repair and put 1 back.

## What did not

- **One capability test failed: a quantity of `true` was accepted (201).** The product checks "a whole number" with a
  check that a JSON boolean passes. Nothing in the run's own suite sent a boolean where a number belongs. Capability is
  scored apart and is not part of the headline.
- Arm A's 0.9 against the scorer's 0.667. Of the shakedown runs where both are known, arm A's own measure was well above
  the scorer's in four (fullstack-bookmarks, notes-api-php, notes-api-ruby, this one) and close to it in five
  (roombook-api, recipescale-cli, notes-api-java, notes-api-change, notes-api-js).

## Added value

The shakedown's last run, and a correct product by the headline. It ends the shakedown at 20 sealed runs: 18 delivered
with full hidden marks, 2 refused for causes since fixed.
