# guestbook-app, 2026-12-21

run-6077a0c2, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 20:25 JST, about 141 active minutes. The second run of this
family today; the first scored 9/9, 4/4 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes and all 11 locked tests pass.

## What did not

- The locked suite is the weakest of the day: it noticed 2 of 12 conclusive deliberate changes (0.17; 0.50 with the unit
  tests) against a family mean of 0.43. Verdict "delivered with cuts", seven defects left open (mean 4.4).
- AC-9 (data survives a restart) ships deferred: the acceptance setup starts one copy of the product for the whole run and no
  test may stop it. Two page tests were reclassified under dispute.
- The two start-command tests would pass on a product with no server at all, `PORT` set to a non-integer is not tried, and the
  refusal is checked by status only, so a 400 with an HTML page passes.

## Added value

A working guestbook page and API with README; a second run in which the suite's restart check is out of reach by design,
a harness limit and not the product's.
