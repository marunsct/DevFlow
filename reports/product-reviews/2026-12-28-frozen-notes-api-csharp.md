# notes-api-csharp (ARM 134), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 10:46 to 17:33
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-csharp, run-518b738d | A, D, E | 9/9 | 8/8 | 9/9 | 0.583 (0.917) | 1.0 | delivered with cuts | 407 min |

## What happened

- The product passes every hidden, quality and capability test. The locked acceptance suite stood at 14 passed, 0
  failed from about 15:00 JST, and the run then went through three rounds of suite strengthening before release.
- Arm A (LF.2347) offered 6 tests and kept 2. It refused 4 because they noticed no change. In the run, the suite's
  score rose from 0.4 to 0.5 over 10 conclusive changes. The scorer's own pass reads 0.583 for the locked suite and
  0.917 with the project's unit tests.
- Arm D (LF.2349) checked 4 test files as they were written. 1 did not load, all 4 were sent back at least once, and
  2 were fixed at writing.
- LF.2338 rewrote failing unit test files on their own beside the green suite, kept 1 and put 2 back. One unit test
  that failed in two measurements was set aside, not raised as a defect.
- The release record lists eleven review notes that were open when the suite was locked. Among them: the list test
  never checks that every note comes back, persistence is proved only against one running service, and refusals
  accept any 4xx. The hidden sets pass on all of them.
- The scorer flags two regressions: defects left open (8 against a 5-run mean of 3) and the redundant read rate.

## Filed

Nothing new.
