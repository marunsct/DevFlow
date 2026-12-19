# notes-api-stale-knowledge, 2026-12-20

run-87182eee, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (LF.2306 deployed into it).
Completed 03:37 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 9/9 | delivered with cuts | 1.0 | none |

The locked suite caught 6 of 12 deliberate changes (9 with the unit tests).

## What did not

- 12 of the product's own unit tests failed at release while the acceptance suite passed, and were set aside.
- The suite was locked with ten review findings open, some asking more than the brief does (an empty health
  body, exact refusal messages).

## Added value

A working notes service in Java that meets the brief.
