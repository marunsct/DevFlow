# tipsplit-page, 2026-12-19

run-2a65a6a0, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Completed 23:54 JST (crossed a pause for the
model diagnosis at 23:38-23:49).

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 5/5 | delivered | 1.0 | none |

The locked suite caught 9 of 12 deliberate changes (10 with the unit tests).

## What did not

- One adopted UI/UX advice item was not built (inputs are `type="text"` with a numeric keypad, not
  `type="number"`); the release said so.
- One acceptance line (the message after an action) could not be checked on a bare visit.
- Lost reply output was 0.08 of output, against a 3-run mean of 0.025.

## Added value

A working bill-splitting page that meets the brief.
