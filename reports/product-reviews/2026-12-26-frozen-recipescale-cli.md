# recipescale-cli (ARM 249), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran with five runs
at once (00:02 to 01:13 12-26 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| recipescale-cli, run-43adcd24 | A, C, D | 9/9 | 4/4 | 5/5 | 1.0 over 5, thin (1.0) | 0.833 | delivered | 71 min |

## What worked

- Full marks on every hidden set in 71 minutes; the locked suite ended 14 passed, 0 failed; verdict "delivered".
- Arm A (strengthener) helped again: it offered 4 tests, all 4 were kept, and the locked suite's mutation score rose from 0.6
  to 1.0 over 5 conclusive changes (the 12-25 run also showed 0.8 to 1.0). Arm D sent back the one test file it
  checked when it was written.

## What did not

- Handoff 0.833: the README does not say how to start the product.
- Redundant reads (0.086) and identical calls (0.050) were both past 1.5x their 5-run means. Neither cost a test.
