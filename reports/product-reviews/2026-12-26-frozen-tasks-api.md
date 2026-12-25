# tasks-api (ARM 276), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 23:23 12-25 to 03:02
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| tasks-api, run-42612495 | A | 10/10 | 7/7 | 8/8 | 0.583 over 12 (0.833) | 1.0 | delivered with known defects | 219 min |

## What worked

- Full marks on every hidden set; the locked suite ended 66 passed, 0 failed.
- Arm A helped: it offered 17 tests, kept 7, and the locked suite's mutation score
  rose from 0.3 to 0.8 before the lock (10 conclusive changes). It refused 4 that could not be cut from their file and 6
  that noticed no change.

## What did not

- One of the release's known defects is false: the stranger replay "failed" because it took a row of the README's
  drawn file tree (`├── start.sh`) for the start line and ran it. The LF.2250 listing check knows only rows that open
  with the bare name. Filed as plan §3.00 item 40; it changes no hidden score, so it is not deployed in the frozen week.
- The release listed 30 gaps in all, most of them design-review contradictions in the specification that an escalation
  left open, and three findings still open when the suite was locked.
- Slow: 219 minutes. Redundant reads were 0.058, against a 5-run mean of 0.020.
- The scorer's mutation score (0.583) is below the strengthener's own read (0.8); the two use different changes, so
  this alone does not show the added tests were lost. LF.2338 fired once and its rewrite was put back.
