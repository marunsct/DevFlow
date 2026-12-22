# league-api, 2026-12-22 (second run)

run-6b3abff5, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 08:55 JST, 110 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 16 locked tests pass. The first run of this family set
aside 22 of the product's own unit tests; this one set aside none.

## What did not

- The locked suite caught 6 of 12 conclusive deliberate changes (0.5; 14 tried). Two changes of an `||` to `&&` in the
  application file (lines 28 and 29) went unnoticed.
- Two locked tests (the refusal of an unknown team and the one that follows it) were set aside as disputed, and both defects
  raised stayed open.
- Open points of the brief (list order, whether two teams may meet twice, case-insensitive matching of team names in a
  match, the body of a refusal) were settled by assumption.

## Added value

A working league service without the pile of disputed unit tests of its first run. The suite still lets half of the
changes through, including two on the lines that decide who may play whom.
