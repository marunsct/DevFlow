# notes-api-csharp (ARM 71), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(08:54-11:33 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-csharp, run-f8c2d723 | A, E | 9/9 | 8/8 | 9/9 | 0.6 (1.0) | 159 min |

## What worked

- Full marks on every hidden set. With the unit tests the scorer's read is 1.0.

## What did not

- Arm A again added nothing: with 4 of 10 conclusive changes unnoticed (0.6), the model offered no test in its one
  round. The fifth such case of the week (plan item 24).
- LF.2338 rewrote 2 failing unit test files and put both back.
- Six notes on the locked suite were open at the lock, for example no test that the service listens on the port in
  `PORT`.
- A finding that `HOST` goes into the listening address unchecked was reported at release as one that "says the
  product loses stored data". It says nothing of the kind: the data-loss reading misfired (added to plan item 23).
- Handoff 0.875.

## Added value

A correct service; its own unit tests, not arm A, make the suite strong.
