# textkit-lib (ARM 121), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 04:36 to 05:29
JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| textkit-lib, run-2e214a7d | A, C, E | 8/8 | 7/7 | 7/7 | 1.0 over 2 conclusive (1.0) | 1.0 | delivered with known defects | 53 min |

## What happened

- Every hidden, quality and capability test passes, in 53 active minutes. The two port and configuration checks
  of the handoff do not apply to a library.
- Arm A (LF.2347) offered no tests. The locked suite read 1.0 before and after, over 2 conclusive changes of 2, so
  the mutation reading rests on very few changes. LF.2338 read "not reached".
- The specification's `truncate` example (AC-8, `"Hello .."`) disagreed with the brief (`"Hello,.."`), and the
  product followed the brief.
- Design review settled five contradictions (DR-9 to DR-13). An escalation left one on "packaging metadata" open.
- A milestone [major] finding was recorded minor and shipped: the docstrings' escape sequences break the documented
  doctest check. That is item 23's shape; no hidden test lost.

## Filed

Added to item 23.
