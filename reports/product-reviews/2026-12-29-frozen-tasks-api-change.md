# tasks-api-change (ARM 142), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12-28 20:47 to
12-29 01:14 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| tasks-api-change, run-ff97985a | A, D, E | 15/15 | 7/7 | 7/7 | 0.833 (0.833) | 0.875 | delivered with known defects | 267 min |

## What happened

- The product passes every hidden, quality and capability test.
- Arm A (LF.2347) offered no tests. The locked suite's score read 1.0 before and after, over 10 conclusive changes
  of 11. LF.2349 (arm D) and LF.2338 read "not reached".
- The suite was locked with four review findings still open. One is a contradiction between two readings of AC-4:
  the tests count a done item past its due date as not overdue, as the brief says. The specification's worked
  example counts it as overdue. The suite kept the brief's reading.
- Four milestone-review findings of a gating severity were open at release:
  - three are about the project's own `test_server.py`, which the review found had never
    run green: one names a helper
    called with a `raw_body` it does not accept, two name expectations the service rightly does not meet;
  - one says `Handler._fail` rolls back the shared database connection without holding its lock.
- The last suite result in the run's record is 84 passed, 0 failed. Earlier it read 51 passed and 87 errors,
  from the helper mismatch.
- Two locked tests were reclassified under dispute (AC-10, AC-12).
- At release the harness gave `start.sh` the default `DATA_DIR` lines, which its own `start.sh` lacked.
- Handoff 0.875: no CI file.

## Filed

Nothing new. The unlocked rollback finding is a real concurrency risk. No hidden or quality test caught it,
including the one that creates items at once.
