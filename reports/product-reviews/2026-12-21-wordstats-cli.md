# wordstats-cli, 2026-12-21

run-9d2b1b58, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 19:36 JST, about 61 active minutes, the fastest run of the
day. The second run of this family today; the first scored 8/8, 6/6 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 30 locked tests pass; verdict delivered.

## What did not

- The mutation score rests on only 3 conclusive changes of 3 tried, too few to compare (nine were redrawn because they broke
  everything).
- Five design-review contradictions about the exit statuses for an unreadable input and an argument error were left open
  by an escalation: the specification states the exit rule in four sections, and the sections do not agree. One locked
  test (stdin JSON) was reclassified under dispute.

## Added value

A working word-statistics command with README, in the shortest time of the day.
