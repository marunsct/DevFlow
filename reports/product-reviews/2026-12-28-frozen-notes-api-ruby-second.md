# notes-api-ruby second (ARM 297), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 17:26 to 21:46
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-ruby, run-772fb465 | A | 9/9 | 8/8 | 9/9 | 0.917 (0.917) | 1.0 | delivered | 260 min |
| notes-api-ruby, run-0710da6c (this morning) | D | 9/9 | 8/8 | 9/9 | 0.5 (0.75) | 1.0 | delivered with known defects | 559 min |

## What happened

- The product passes every hidden, quality and capability test, and the run delivered.
- The locked acceptance suite stood at 15/15 before the strengthening rounds. This run's locked suite did not have
  this morning's raw-response test bug (plan item 52), and it finished in less than half the active time.
- Arm A (LF.2347) offered 2 tests and kept both. In the run, the suite's score rose from 0.5 to 0.9 over 10
  conclusive changes. The scorer's own pass reads 0.917.
- LF.2338 rewrote failing unit test files on their own beside the green suite, kept 1 and put 1 back.
- One locked test was reclassified under dispute: AC-10, the unit-test command and its JUnit report.
- The scorer flags one regression: the prefill to decode ratio (8.5 against a 5-run mean of 5.0).

## Filed

Nothing new.
