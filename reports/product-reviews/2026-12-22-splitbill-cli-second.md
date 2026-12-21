# splitbill-cli, 2026-12-22 (second run)

run-21e009cf, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 07:14 JST, 70 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 3/4 | all present | **silent loss**: one edge test (rounding) |

## What worked

Every hidden test passes and all 18 locked tests pass. The locked suite caught all 12 of 12 conclusive deliberate changes
(mutation 0.83 including inconclusive).

## What did not

- A quality test is lost: for a 100.00 bill split three ways the product answers {anna 66.66, ben -33.33, cara -33.33}
  where the expected balances are 66.67, -33.33, -33.33. The odd cent is dropped from the person who paid instead of being
  settled, so the person owed money is a cent short; the hidden tests do not try an uneven split. The scoring records it as a
  silent loss: the verdict reads "delivered" with nothing in it about the rounding.
- Nine defects raised, seven left open. Three locked tests were set aside as disputed (an invalid amount's message, a
  directory given as the file, and a third).
- Three design-review findings were settled where the specification contradicted itself about the layout of a line and the
  plain-text balance sign convention.
- Brief open points (the default output layout, the exit code, a repeated name, a payment line ending in `|`) were settled by
  assumption.

## Added value

A fast, well-detected tool whose arithmetic hides a one-cent error in the one case the user is likely to hit (a bill that
does not divide evenly), reported neither by the verdict nor by the locked suite.
