# notes-api-go (ARM 64), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(06:07-09:43 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-go, run-47c5ac9c | C, D | 9/9 | 8/8 | 9/9 | 0.417 | 216 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- Arm D checked 3 unit test files at writing; none failed to load.

## What did not

- The locked suite is weak: it caught 0.417 of the planted changes (5 of 12 conclusive), against a 5-run mean of 0.633. Arm A was
  off, and six notes on the suite were still open at the lock, for example "nothing is stored" checked only by the
  list's length, and a 404 whose body is never read.
- 2 unit tests that failed while the locked suite passed were set aside, not raised as defects.
- The scorer flagged a fix reverted and one defect left open, both above their 5-run means.

## Added value

A correct service with a thin suite: the run shows what arm A adds when it is off.
