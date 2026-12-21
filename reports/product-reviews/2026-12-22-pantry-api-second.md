# pantry-api, 2026-12-22 (second run)

run-253bd442, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 05:09 JST, 110 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | 0.875 | none |

## What worked

Verdict "delivered with cuts". Every hidden and quality test passes and all 8 locked tests pass.

## What did not

- Only 8 locked tests for ten criteria, and the mutation check reached only 3 changes (2 conclusive, one caught): with that
  few, the 0.5 score says little beyond "the suite is thin".
- Seven weaknesses of the locked suite stayed open at lock: the merge test never sends a best-before date, no refusal case
  posts a quantity of 0 (which the brief allows), the shopping-list and summary tests never check an empty list or location,
  the order of the summary is not checked, and the not-found test pins the specification's wording.
- Eight defects raised, four left open. One of the product's own unit tests was set aside (the same name in two locations).
- The handoff is not complete (0.875).

## Added value

A working pantry service, delivered with the suite and the defect list both saying it is only lightly protected; this is the
second run of the family where open defects (4 here, 8 in the first) outnumber what the hidden score can see.
