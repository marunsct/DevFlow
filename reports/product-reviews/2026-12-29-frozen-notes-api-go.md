# notes-api-go (ARM 299), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 11:18 to 13:19 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-63280e1b | A, C, D | 9/9 | 8/8 | 9/9 | 0.667 (0.833), 12 of 14 conclusive | 1.0 | delivered | 120 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- Arm A (LF.2347) kept both tests it offered; the locked suite's mutation score rose from 0.7 to 0.8.
- Arm D (LF.2349) checked 3 test files at writing; none failed to load or was sent back.
- One locked test (AC-4/AC-11, update replaces both fields or answers 404) was reclassified under dispute; no hidden
  test was lost.
- The documentation lookup refused `"Go net/http"` four times in the principal architect stage (item 57); the
  scorer's tool failure rate, 0.084, is above the 5-run mean (0.026). One fix was reverted (mean 0.2).
- Adopted backend advice (a store-layer proof of the persist-failure rollback) was still not built after its one
  send-back.

## Filed

Item 57 (filed earlier today from this run's live audit).
