# notes-api (ARM 148), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 05:31 to 09:50 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api, run-4c0a591f | A, D, E | 9/9 | 8/8 | 9/9 | 0.75 (0.917) | 1.0 | delivered with known defects | 258 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check.
- Arm A (LF.2347) kept 4 tests (it records 4 offered, 4 kept, 2 refused for changing the product). The run's locked
  suite rose from 0.5 to 0.9. It was in its strengthening stages at
  every check from 08:37 to 09:37 JST.
- LF.2338 fired: three unit test files rewritten beside the green suite, 1 kept and 2 put back. At release 1 unit
  test was set aside.
- The sprint was refused with every locked test passing; the escalation (DR-15) left that open, with two
  code-review majors on the product's own unit tests. It is item 56's shape. This time the verdict was "delivered
  with known defects", not a false alarm.
- The suite was locked with eleven review notes still open, several about loose error-body checks.

## Filed

Second case added to item 56.
