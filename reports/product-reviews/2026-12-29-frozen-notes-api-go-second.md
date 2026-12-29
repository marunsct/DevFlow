# notes-api-go (ARM 232), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 21:46 to 23:16 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-3828d0ef | A, C | 9/9 | 8/8 | 9/9 | 0.75 (0.833) | 1.0 | delivered | 91 min |

## What happened

- 91 active minutes, none paused. Four defects raised, two fixed, none left open or reverted. No KPI past 1.5x its
  5-run mean.
- Arm A (LF.2347) offered one strengthening and kept it, lifting the locked suite from 0.8 to 0.9 on its own read
  before the last lock.
- Design review left a [major] open at an escalation: the AC-9 test as specified could not pass against the setup the
  specification itself fixes.

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm. Handoff is complete.
- The scorer's read: 0.75 on the locked suite, 0.833 with the unit tests. It missed `false` made `true` at `store.go`
  line 207. Four contract lines (AC-10's 404 for non-integer or unknown ids among them) were not checked at release.
- Against the morning run (A, C, D: 9/9, 8/8, 9/9, 0.667 (0.833), 120 min, delivered): the same marks, a slightly
  stronger locked suite, in three quarters of the time.

## What follows

- Nothing new to file.
