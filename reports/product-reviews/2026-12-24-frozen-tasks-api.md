# tasks-api (ARM 251), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(10:31-14:40 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| tasks-api, run-bc8d4320 | C, D, E | 10/10 | 7/7 | 8/8 | 0.667 (0.917) | 249 min (248 active) |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- Arm D checked 3 unit test files at writing: 1 sent back and fixed there. The unit tests lift the scorer's read
  from 0.667 to 0.917.

## What did not

- Four locked tests (tokens, the port and data folder, restarts) were moved under dispute.
- A change at `auth.py` line 20 (`or` made `and`) went unnoticed by the locked suite; arm A was off.
- 5 defects were left open and one fix was reverted, both above their 5-run means.
- At 248 active minutes it ran past the 240 green budget and was not stopped: the budget is read only when work is
  handed on, so a run past it in its last stretch still finishes.

## Added value

The largest small brief, with accounts and tokens, delivered correct.
