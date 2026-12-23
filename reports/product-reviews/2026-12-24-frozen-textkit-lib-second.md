# textkit-lib (ARM 61), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on, no arm on. Ran at ten
runs at once (05:57-07:07 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| textkit-lib, run-d47a8534 | none | 8/8 | 7/7 | 7/7 | 1.0 (1.0) | 70 min |

## What worked

- Full marks everywhere, and handoff 1.0, in 70 minutes with no arm on. The suite caught every planted bug.

## What did not

- At least four review notes were open at the lock. One is a repeat-call test for AC-10 that proves only that two
  calls agree. Another is that no test pins the brief's own word-count example.

## Added value

A small library this model builds well with or without the arms. It is a useful arms-off point beside the week's
first textkit run (8/8, all arms on, mutation 1.0 on a thin sample).
