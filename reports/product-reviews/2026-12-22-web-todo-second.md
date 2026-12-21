# web-todo, 2026-12-22 (second run)

run-9fdb582d, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 03:10 JST, 81 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 11 locked tests pass. The locked suite caught 7 of 12
conclusive deliberate changes (0.58; 13 tried).

## What did not

- Five locked tests (the add/edit/delete walkthrough, persistence across a reload, and others) were set aside as disputed.
- Seven defects raised, two left open; a design-review escalation about the project's `package.json` stayed open because the
  specification described it in two ways.
- Open points of the brief (an empty title, whether the edit field closes after saving, whether the chosen filter survives a
  reload, list order) were settled by assumption.

## Added value

A working page whose page-level tests are the ones set aside: the run is delivered on the strength of its API and unit
checks, which a user of the page would not see.
