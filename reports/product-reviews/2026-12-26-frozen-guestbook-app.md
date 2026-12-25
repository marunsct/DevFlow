# guestbook-app (ARM 168), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 04:33 to 06:21
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| guestbook-app, run-36e48686 | A, C | 9/9 | 4/4 | 7/7 | 0.917 over 12 (1.0) | 1.0 | delivered | 108 min |

## What worked

- Full marks on every hidden set. The locked suite ended 14 passed, 0 failed, and the verdict was "delivered".
- Arm A made the suite: it offered 6 tests and all 6 were kept, and the suite's mutation score rose from 0.2 to 1.0 by its own read
  (10 conclusive changes). The scorer's own read agrees the suite is strong, at 0.917.

## What did not

- Two fixes were reverted, against a 5-run mean of 0.8. Neither cost a test.
