# signups-api, 2026-12-22 (third run)

run-ba9a8774, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on** (the first scored on-arm run).
Finished 19:34 JST, wall 118 minutes. Not mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes. The locked suite caught 7 of 10 deliberate changes (0.70). 5 defects were raised
and none reverted. This is the first scored run with LF.2338 on; one run says nothing yet about its effect.

## What did not

- Verdict "delivered with known defects". A gating milestone finding stayed open at release: the unit proof the
  specification names for AC-9 does not exist.
- The design review left a length limit on `name` open. The specification set it; the brief never did.
- One locked test about a restart was reclassified under dispute.
- One write line of the interface contract was never sent an unparsable body.

## Added value

A correct service; the verdict is held down by a specification detail and a missing unit proof, not by the product.
