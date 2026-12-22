# notes-api, 2026-12-22 (fourth run)

run-acca53d5, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:28 JST, 128 active minutes (wall 128), not
mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes.

## What did not

- Verdict "delivered with known defects". A milestone review's [major] finding (the README still documents the rules
  this milestone replaced) was recorded as minor and stayed open. Reviews have filtered findings below their severity
  like this in earlier runs too.
- The locked suite caught 5 of 12 deliberate changes (0.42), or 9 of 12 with the unit tests included (0.75). Its lock
  notes name the holes: operations are checked by status code only, and one loopback assertion compares two values the
  suite made itself, so it cannot fail.
- Five defects were left open (five-run mean 1), and three fixes were reverted.

## Added value

The product is right, but the handoff documentation is out of date and the locked suite is weak. Of today's notes-api
runs, this one's suite is the weakest.
