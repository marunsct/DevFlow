# accesslog-cli (ARM 57), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(04:17-06:22 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| accesslog-cli, run-22b96be9 | A, C, D, E | 9/9 | 4/4 | 6/7 | 0.75 (0.833) | 0.833 | 125 min |

## What worked

- Every hidden and quality test passes.
- Arm A found nothing to add: the suite already caught 0.9 of 10 changes before the lock.
- Arm D sent 2 of 3 test files back at writing, and both were fixed there.

## What did not

- One capability test fails, and it is a real defect. A log line whose status or size is not a number should be
  skipped and count for nothing. The product counted such lines (2 requests, 310 bytes, where 1 and 10 were expected).
- At least five review notes were open at the lock. One is the missing check that `-` counts as 0 bytes rather than
  being dropped, which sits next to the defect above.

## Added value

A good tool with one real gap at the edge of its input rules, which no locked test held.
