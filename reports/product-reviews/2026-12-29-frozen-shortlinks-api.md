# shortlinks-api (ARM 223), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12-28 23:49 to
12-29 04:32 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| shortlinks-api, run-8de194ea | A, C | 8/8 | 4/4 | 7/7 | 1.0 over 4 conclusive of 6 (1.0) | 1.0 | delivered | 283 min |

## What happened

- The product passes every hidden, quality and capability test, and every handoff check.
- Arm A (LF.2347) offered no tests. The locked suite's score read 1.0 before and after, over 4 conclusive changes of
  6. LF.2338 read "not reached".
- The scorer's mutation pass reached only 4 conclusive changes of 6 tried, so its 1.0 rests on few changes.
- It was in technical_lead at both the 02:22 and 03:07 JST checks; one of its model calls there took 225 s.
- The suite was locked with five review findings on its tests still open (AC-6/AC-17, AC-9/AC-18, AC-15, AC-18
  twice). One is that no test shows a deleted code is free again.
- The scorer flagged one reply lost to its length cap (5-run mean 0.2).

## Filed

Nothing new.
