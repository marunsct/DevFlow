# web-todo-react, 2026-12-20

run-ea73a897, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (LF.2304 deployed into it at
00:21). Completed 00:31 JST after 128 active minutes, 97 of them after the first pass.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 6/6 | delivered with known defects | 1.0 | none |

The locked suite caught 9 of 12 deliberate changes (11 with the unit tests).

## What did not

- The task list's name "Tasks" sits on a `section`, not the list, so it is not on the list in every state. The
  page check's finding was closed without a fixer until LF.2304; after it a fixer had it once and did not do it.
  The release said so.
- Six fixes were reverted and five defects left open (means 0.2 and 2.4); the sprint was re-planned twice.
- Five of the product's own unit tests were set aside at release: they failed while the acceptance suite passed.

## Added value

A working to-do page with filters, editing and data kept over a reload.
