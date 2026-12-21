# fullstack-bookmarks, 2026-12-22 (second run)

run-ab67d012, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 03:00 JST, 234 active minutes (wall 236). Paused
once for the citron deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 21 locked tests pass.

## What did not

- The longest run of the stretch (234 minutes) for a result the hidden tests rate equal to the short ones.
- The locked suite caught 5 of 12 conclusive deliberate changes (0.42), with nothing inconclusive.
- Fifteen defects raised, eight left open. Eight weaknesses of the locked suite stayed open at lock: nothing proves the
  `start.sh` contract, the newest-first test compares only its own two records, the delete test expects an answer the web
  framework does not give, and the empty-tag test pins a value the brief never states.
- A [major] design-review finding was settled with the specification still holding a maximum title length the brief never
  sets.

## Added value

A working full-stack bookmark page whose open defect count is the highest of today's runs: the hidden score cannot see it,
and a user would meet those defects first in the delivery notes.
