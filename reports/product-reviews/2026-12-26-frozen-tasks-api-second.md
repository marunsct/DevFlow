# tasks-api, second run of the day (ARM 109), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 17:47 to 19:33
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| tasks-api, run-521a4dfe | A, C, E | 10/10 | 7/7 | 8/8 | 0.75 over 12 (0.833) | 1.0 | delivered | 105.4 min |

## What worked

- Full marks on every hidden set and a plain "delivered" verdict; the locked suite ended 25 passed, 0 failed.
- Arm A fired: 3 tests offered, 3 kept, and the suite's read before its last lock went 0.6 to 0.7 over 10 conclusive
  changes. The final read was 0.75 over 12.

## What did not

- The suite still missed `True` made `False` at `tasks_api/main.py` line 74, among others.
- 105 active minutes, against 35 for this morning's tasks-api change run (a different, smaller brief).
