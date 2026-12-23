# notes-api-php (ARM 46), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483, then b8430861 from 00:35 JST (LF.2369;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (23:34-01:47 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-php, run-6729b2e5 | C, D | 9/9 | 8/8 | 9/9 | 0.583 (0.667) | 133 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0, no defect left open.
- Arm D checked 3 test files at writing and sent 2 back; both were fixed there.

## What did not

- Eleven review notes open at the lock, among them a health test that checks only the status, a list test that would
  pass a list missing notes (`length >= titles.length`), and the brief's tolerance rule for an empty title held to a
  test the reviewer disputed. Mutation 0.583 shows the cost. Item 1 again.

## Added value

A correct PHP service under a middling suite; nothing new for the harness.
