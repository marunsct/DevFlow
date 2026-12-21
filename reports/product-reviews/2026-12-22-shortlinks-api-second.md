# shortlinks-api, 2026-12-22 (second run)

run-b5893c91, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 01:46 JST, 98 active minutes (wall 101). The run
was paused once for a deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes and all 18 locked tests pass; two defects raised, one left open.

## What did not

- Verdict "delivered with cuts". Four weaknesses of the locked suite were left open at lock: the list test proves only
  its own two links appear; the status test never covers the 404 side of three routes; a caller-chosen code outside the
  generated-code rule is untested; the link shape is not checked after a follow or a restart.
- The locked suite caught 4 of 5 conclusive deliberate changes (0.8); two further changes were inconclusive.
- 40 of the product's own unit tests were set aside because they failed in two measurements while the locked suite passed
  in full: a large amount of test code that nothing trusts.
- Open points of the brief (the code for a bad address, list order, a caller-chosen code's format) were settled by assumption.

## Added value

A working short-link service with a README, but the two sets of tests disagree about its behaviour, so a later change
would not be protected by them as the pass count suggests.
