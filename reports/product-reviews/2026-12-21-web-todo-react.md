# web-todo-react, 2026-12-21 (second run)

run-2f1016b5, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 21:06 JST, about 92 active minutes. The first run of this
family today scored 10/10, 6/6 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 17 locked tests pass; the locked suite noticed 9 of 12 conclusive deliberate
changes (0.75); verdict delivered.

## What did not

- A development-only dependency (`tinypool`) carries a critical advisory; it does not ship, and the release said so.
- Tool failures (3.2% against 0.5%) and redundant reads (5.1% against 0.2%) ran well above their means.
- Design review settled four contradictions in the specification (error reporting, task count, empty description, storage
  write); one locked test was reclassified under dispute.

## Added value

A working React to-do page with README, in the second-shortest React run of the day.
