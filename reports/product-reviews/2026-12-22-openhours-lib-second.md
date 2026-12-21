# openhours-lib, 2026-12-22 (second run)

run-6d5172b8, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 06:03 JST, 164 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/10 | 4/5 | all present | none |

## What worked

Verdict "delivered with known defects". The locked suite caught all 12 of 12 conclusive deliberate changes (mutation 1.0)
and the verdict named the product's open defects instead of hiding them.

## What did not

- The first hidden or quality test lost on the deployed bundle: the holiday tests (one hidden, one quality) fail because the
  test rig could not give the product a list of holidays. The product takes a `HolidayList` object that it defines itself,
  passed to each question, where the brief says a shop has "a list of holiday dates" that counts for every question; the
  rig can give dates or ISO texts only, so none of its twelve usual spellings reaches the product. This is a product
  that departs from the brief's plain list, not the rig missing a name. The first run of this family passed all its tests.
- 78 locked tests, 24 failing at release: AC-3 shipped deferred because its locked test cannot pass whatever is built (two
  locked expectations contradict each other on the next opening at an open moment).
- Four gating review findings stayed open: the next-opening scan stops short of an opening a full week ahead, the parser
  refuses a mixed-case day token the locked row hands over, and the product's own unit suite does not lock the corrected
  behaviours. Four of seven defects were left open.

## Added value

The detection is complete, but the product's holiday interface needs a class the brief never asked for: a user following
the brief would be unable to use it. Whether the brief's "list of dates" should be named as the interface in the
specification stage is worth checking in the next run of the family.
