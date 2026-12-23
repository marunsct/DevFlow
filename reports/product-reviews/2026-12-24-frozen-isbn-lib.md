# isbn-lib (ARM 60), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(05:43-07:13 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| isbn-lib, run-a7ad0a7b | A, E | 9/9 | 6/6 | 7/7 | 0.917 (0.917) | 90 min |

## What worked

- Full marks everywhere, and handoff 1.0, in 90 minutes.
- Arm A found nothing to add: the suite already caught all 10 changes it tried before the lock.

## What did not

- At least six review notes were open at the lock, all on how exactly the tests hold the brief's rules. One error
  message is matched by a search rather than in full. Some tab and newline cases are asserted where the brief speaks
  only of hyphens and spaces. One refusal test includes prefixes the brief may not rule out.

## Added value

A correct small library with a strong suite.
