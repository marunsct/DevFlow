# web-todo-react, 2026-12-22 (second run)

run-93e30a97, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 09:14 JST, 84 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 10 locked tests pass. The locked suite caught 11 of 12
conclusive deliberate changes (0.92), the best figure of the stretch for a page.

## What did not

- Five of six defects were left open. Two development-only dependencies carry known advisories (parse5 high, tinypool
  critical); they do not ship.
- Three escalations stayed open because the specification contradicted itself about where the list is stored and about the
  user-visible message.
- Open points of the brief (the feedback on adding with no title, the filter on first load and after a refresh) were settled by
  assumption.

## Added value

A React page whose small locked suite (10 tests) catches nearly every change: the narrowest brief in the set gives the
suite writer the least room to leave gaps. The open items are about dependencies and the specification, not behaviour.
