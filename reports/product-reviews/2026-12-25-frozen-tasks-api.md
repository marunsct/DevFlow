# tasks-api (ARM 186), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at three to ten runs
at once (00:26-03:48 JST), through the night's memory kills.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|---|
| tasks-api, run-fcdbb73b | C, E | 10/10 | 7/7 | 8/8 | 0.5 (0.917) | 1.0 | 202 min |

## What worked

- Full marks on every hidden set, handoff 1.0, locked suite 61/61, verdict honest (delivered with known defects).
- The unit tests carry the suite: mutation 0.917 with them.

## What did not

- The locked acceptance suite alone caught half the changes (0.5): `tasks_api/auth.py` line 24 and `tasks_api/db.py`
  line 12 went unnoticed. Arm A was off.
- Two unit tests were marked skipped at release after the CI file's unit step failed them while the locked suite
  passed; LF.2338 rewrote 6 failing unit test files beside the green suite, kept 3 and put 3 back.

## Added value

A correct service with a thin locked suite and strong unit tests.
