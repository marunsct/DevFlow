# notes-api-ruby (ARM 189) and web-todo (ARM 245), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| notes-api-ruby, run-d6882f60 | A, D | 9/9 | 8/8 | 9/9 | 0.583 over 12 (0.667) | 1.0 | delivered | 91 min (06:11-07:42 JST) |
| web-todo, run-190b64bb | C, D, E | 10/10 | 6/6 | 6/6 | 0.417 over 12 (1.0) | 1.0 | delivered | 83 min (06:21-07:44 JST) |

## notes-api-ruby

- Full marks on every hidden set. The locked suite ended 17 passed, 0 failed, and no KPI was past 1.5x its 5-run mean.
- Arm A fired but kept nothing. It offered 11 tests: 4 never ran and 7 noticed no change, so the suite's score stayed
  at 0.7 by its own read. On the 12-25 notes-api-ruby run, too, it offered nothing; the probe there found the
  changes landed in an unserved duplicate base class (plan §3.00 item 24).
- Arm D checked 2 test files when they were written, and both were fine.

## web-todo

- Full marks on every hidden set. The locked suite ended 16 passed, 0 failed, and the verdict was "delivered".
- The locked suite alone is weak (0.417, against a 4-run mean of 0.729). The unit tests kill every change (1.0), so
  the product is well tested overall, but the acceptance suite that gates the release is not. Arm A was off.
