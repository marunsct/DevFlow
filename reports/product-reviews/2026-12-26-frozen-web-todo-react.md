# web-todo-react (ARM 122), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:48 to 15:11
12-26 JST; it kept running through the 14:48-15:01 host memory dip (the guard paused two other runs).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| web-todo-react, run-d81be980 | A, D, E | 10/10 | 6/6 | 6/6 | 0.917 over 12 (1.0) | 1.0 | delivered_with_known_defects | 83 min (83.3 active) |

## What worked

- Full marks on every hidden set; the locked suite ended 20 passed, 0 failed.
- Arm A fired and helped: 8 tests offered, 8 kept, and the suite's mutation read before its last lock went from 0.5
  to 1.0 over 10 conclusive changes. The final read was 0.917 over 12, and 1.0 with the unit tests.
- Arm D (LF.2349) fired: of 2 test files checked as they were written, 1 was sent back and fixed at writing.

## What did not

- Two fixes were reverted (5-run mean 1.2), and the release listed 19 gaps it knew it had not proven. Neither cost a
  hidden test.
