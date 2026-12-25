# notes-api-rust (ARM 175, arms D E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms D and E on,
arms A and C off. Ran 16:51 to 18:25 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-rust, run-05d61d39 (this run) | D, E | 9/9 | 8/8 | 9/9 | 0.667 (0.667), thin: 3 conclusive | 93 min |
| notes-api-rust, run-137e12ad | C, D | 9/9 | 8/8 | 9/9 | 0.833 (1.0) | 309 min |
| notes-api-rust, run-68e529ca | A, E | 9/9 | 8/8 | 9/9 | 0.583 (0.583) | 210 min |
| notes-api-rust, run-bcfa1d9f | C | 9/9 | 8/8 | 9/9 | 0.7 (0.7) | 209 min |

## What worked

- Full marks on every hidden set and handoff 1.0. Visible 1.0 against hidden 1.0.
- 93 active minutes, the fastest of the week's four notes-api-rust runs (the others took 209 to 309 minutes).
- Arm D checked 2 unit test files when written; both loaded and none needed sending back.

## What did not

- **It shipped with its own locked suite at 19 passed, 2 failed**, and 4 of 18 criteria deferred. The verdict says so
  (delivered with known defects), and the hidden tests found no fault behind those failures, so the locked suite held
  the product to more than the hidden tests do, or the 2 failing tests are themselves wrong. That is worth reading
  after the week.
- The mutation read is thin (3 conclusive changes) and not compared. The release named 23 gaps it did not prove.
