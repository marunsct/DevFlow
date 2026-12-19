# league-api, 2026-12-19

run-fe722bb5, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 21:41 JST; later
deploys). Completed about 23:10 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 6/6 | delivered | 1.0 | none |

The locked suite caught 10 of 12 deliberate changes (11 with the unit tests).

## What did not

- The stack had no pack, so no probe ran against its contract lines (in the improvement plan).
- One acceptance test carries a criterion it does not check, and was locked that way.

## Added value

A working five-a-side league service that meets the brief.
