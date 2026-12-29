# isbn-lib (ARM 146), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 20:33 to 21:47 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| isbn-lib, run-a7210449 | A, D, E | 9/9 | 6/6 | 7/7 | **1.0** (1.0) | 1.0 | delivered | 74 min |

## What happened

- 74 active minutes, none paused, no defect raised. Arm D checked 4 test files as written, sent 2 back and both were
  fixed at writing. Arm A offered nothing: the locked suite already caught every change (1.0 -> 1.0).
- The scorer flagged one regression: tool-failure rate 0.033 (5-run mean 0.018).

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm. The locked suite caught all 12 conclusive changes.
- Four gaps were named at lock and left open, among them AC-6's conversion tests skipping any text `is_valid` does not
  call invalid, and an AC-7 subprocess that imports the package only because of its working directory. Four contract
  lines were not checked at release.
- Against the 12-28 run (A, C: the same marks and mutation, 244 min, delivered with known defects): the same product
  quality in under a third of the time, with a clean verdict.

## What follows

- Nothing new to file.
