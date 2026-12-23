# notes-api-rust (ARM 31), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64, then 1c95d483 from 19:23 JST (LF.2368;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (18:21-23:30 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-rust, run-137e12ad | C, D | 9/9 | 8/8 | 9/9 | 0.833 (1.0) | 309 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0; the locked suite caught most changes (0.833) and
  the unit tests the rest.
- Arm D checked 2 test files at writing: one fixed there, one sent back, one did not load.

## What did not

- Slow and churning: 309 minutes, four fixes reverted (five-run mean 1.4), identical calls 4.0% (mean 0.6%), four
  defects left open. LF.2338 rewrote two unit test files beside the green suite and put both back; one unit test was
  set aside.
- Ten review notes open at the lock (title stored exactly as sent, every note listed, `Content-Type`, unknown keys,
  refusal codes accepted as either 400 or 422). Item 1 again.
- The start line (`./start.sh`) was not checked at release: the testing role may not run it.

## Added value

A correct Rust service, built the slow way: the arms C and D measured here (+59 minutes of second pass so far) show
again as time, not score.
